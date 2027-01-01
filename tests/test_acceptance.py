"""HTTP acceptance checks using disposable image libraries and fake OS actions.

Run with: python -m pytest tests/test_acceptance.py -q
No test changes the real desktop, invokes Explorer, or sends files to the trash.
"""

from __future__ import annotations

import http.client
import io
import json
from pathlib import Path
import re
import sys
import threading
import time

from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server
import library


class LocalApp:
    def __init__(self, root: Path):
        self.root = root
        self.base = root / "app"
        self.data = root / "data"
        self.images = root / "images"
        self.images.mkdir()
        (self.base / "web" / "assets").mkdir(parents=True)
        (self.base / "web" / "index.html").write_text(
            '<!doctype html><html><head><meta name="api-token" '
            'content="__API_TOKEN__"></head><body>acceptance fixture</body></html>',
            encoding="utf-8",
        )
        (self.base / "web" / "assets" / "allowed.txt").write_text(
            "public asset", encoding="utf-8"
        )
        (self.base / "secret.txt").write_text(
            "PRIVATE_ACCEPTANCE_SENTINEL", encoding="utf-8"
        )
        self.httpd = None
        self.thread = None
        self.start()

    def start(self):
        self.httpd = server.create_server(
            base_dir=self.base, data_dir=self.data, library_dir=self.images, port=0
        )
        self.host, self.port = self.httpd.server_address[:2]
        assert self.host in {"127.0.0.1", "::1"}
        self.origin = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        status, _, html = self.request("GET", "/")
        assert status == 200
        token = re.search(
            r'<meta\s+name="api-token"\s+content="([^"]+)"', html.decode("utf-8")
        )
        assert token and token.group(1) != "__API_TOKEN__"
        self.token = token.group(1)
        assert self.token == self.httpd.token

    def close(self):
        if self.httpd is not None:
            self.httpd.close()
            self.thread.join(timeout=5)
            assert not self.thread.is_alive(), "Server did not release its HTTP worker"
            self.httpd = None

    def restart(self):
        self.close()
        self.start()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def post(self, path, payload, *, token=True, extra_headers=None, expected=200):
        headers = {"Content-Type": "application/json", "Origin": self.origin}
        if token:
            headers["X-App-Token"] = self.token
        headers.update(extra_headers or {})
        status, _, body = self.request(
            "POST", path, json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers
        )
        data = json.loads(body)
        if expected is not None:
            assert status == expected, (path, status, data)
        return status, data

    def state(self):
        status, _, body = self.request("GET", "/api/state")
        assert status == 200
        state = json.loads(body)
        assert all(
            name in state
            for name in ("items", "albums", "folders", "history", "stats", "scan", "screen", "current_id")
        )
        return state

    def until(self, predicate, *, timeout=15):
        end = time.monotonic() + timeout
        last = None
        while time.monotonic() < end:
            self.post("/api/scan", {})
            last = self.state()
            if predicate(last):
                return last
            time.sleep(0.12)
        raise AssertionError(f"Timed out waiting for library state: {last!r}")

    def imported(self, count):
        return self.until(lambda state: len(state["items"]) == count)

    def image(self, filename, size=(800, 500), color=(80, 150, 210)):
        path = self.images / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", size, color).save(path)
        return path


@pytest.fixture(autouse=True)
def no_real_os_actions(monkeypatch):
    """A regression must never let an HTTP test affect the user's desktop."""
    calls = []

    def blocked(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("Acceptance tests must explicitly mock every OS action")

    monkeypatch.setattr(library.windows_integration, "apply_wallpaper", blocked)
    monkeypatch.setattr(library.windows_integration, "reveal_file", blocked)
    monkeypatch.setattr(library, "send2trash", blocked)
    yield
    assert calls == [], "An acceptance test reached an unmocked OS action"


@pytest.fixture
def app(tmp_path):
    instance = LocalApp(tmp_path)
    try:
        yield instance
    finally:
        instance.close()


def by_filename(state):
    return {item["filename"]: item for item in state["items"]}


def assert_json_error(status, data):
    assert 400 <= status < 600
    assert isinstance(data.get("error"), str) and data["error"].strip()
    assert re.search(r"[\u4e00-\u9fff]", data["error"]), "Errors should explain the problem in Chinese"


def test_recursive_import_complete_image_media_and_changed_dimensions(app):
    app.image("nested/海边-4K.png", (800, 500))
    app.image("portrait.JPG", (120, 240))
    (app.images / "readme.txt").write_text("not an image", encoding="utf-8")
    state = app.imported(2)
    items = by_filename(state)
    landscape = items["海边-4K.png"]
    assert (landscape["width"], landscape["height"]) == (800, 500)
    assert not landscape["missing"]
    assert landscape["size"] == Path(landscape["path"]).stat().st_size
    assert state["stats"]["total"] == 2
    assert state["stats"]["pending"] == 2
    assert len(state["folders"]) == 1
    assert state["folders"][0]["exists"] is True
    for suffix in ("", "?thumb=1"):
        status, headers, body = app.request("GET", f'/media/{landscape["id"]}{suffix}')
        assert status == 200
        assert next(v for k, v in headers.items() if k.lower() == "content-type").startswith("image/")
        with Image.open(io.BytesIO(body)) as decoded:
            decoded.load()
            if suffix:
                assert 0 < decoded.width <= 640
            else:
                assert decoded.size == (800, 500)
    app.image("nested/海边-4K.png", (480, 270), (200, 100, 140))
    changed = app.until(
        lambda state: by_filename(state)["海边-4K.png"]["width"] == 480
    )
    assert by_filename(changed)["海边-4K.png"]["id"] == landscape["id"]
    assert by_filename(changed)["海边-4K.png"]["height"] == 270


def test_incomplete_image_stays_out_until_decodable_and_stable(app):
    incomplete = app.images / "still-writing.png"
    incomplete.write_bytes(b"\x89PNG\r\n\x1a\npartial")
    for _ in range(4):
        app.post("/api/scan", {})
        time.sleep(0.15)
        assert app.state()["items"] == []
    app.image("still-writing.png", (321, 123))
    item = app.imported(1)["items"][0]
    assert (item["width"], item["height"]) == (321, 123)
    assert not item["missing"]


def test_background_watcher_imports_without_manual_refresh(app):
    app.image("automatic.png", (640, 360))
    deadline = time.monotonic() + 12
    state = app.state()
    while not state["items"] and time.monotonic() < deadline:
        time.sleep(0.2)
        state = app.state()
    assert len(state["items"]) == 1, "Dropping a file must work without POST /api/scan"
    assert state["items"][0]["filename"] == "automatic.png"
    assert (state["items"][0]["width"], state["items"][0]["height"]) == (640, 360)


def test_batch_metadata_albums_version_groups_and_preserved_fields(app):
    first_path = app.image("original.png")
    second_path = app.image("高清.png", (1600, 1000))
    items = app.imported(2)["items"]
    ids = [item["id"] for item in items]
    _, album = app.post("/api/albums", {"name": "雨天与冰蓝"})
    assert isinstance(album["id"], str)
    app.post(
        "/api/items/update",
        {"ids": ids, "favorite": True, "reviewed": True, "tags": ["蕾姆", "清凉"], "album_ids": [album["id"]]},
    )
    app.post("/api/items/update", {"ids": [ids[0]], "title": "我的桌面", "notes": "保留原始文件", "version_label": "高清版"})
    _, group = app.post("/api/groups", {"ids": ids, "name": "同一作品"})
    assert isinstance(group["group_id"], str) and group["group_id"]
    state = app.state()
    assert state["stats"]["favorites"] == 2
    assert state["stats"]["pending"] == 0
    assert state["albums"][0]["count"] == 2
    for item in state["items"]:
        assert item["favorite"] is True and item["reviewed"] is True
        assert set(item["tags"]) == {"蕾姆", "清凉"}
        assert item["album_ids"] == [album["id"]]
        assert item["group_id"] == group["group_id"]
    changed = next(item for item in state["items"] if item["id"] == ids[0])
    assert changed["title"] == "我的桌面" and changed["notes"] == "保留原始文件"
    assert changed["version_label"] == "高清版"
    app.post("/api/items/update", {"ids": [ids[0]], "group_id": None, "tags": [], "favorite": False})
    updated = {item["id"]: item for item in app.state()["items"]}
    assert updated[ids[0]]["group_id"] is None
    assert updated[ids[0]]["tags"] == []
    assert updated[ids[0]]["reviewed"] is True
    assert updated[ids[1]]["group_id"] == group["group_id"]
    app.post("/api/albums/delete", {"id": album["id"]})
    state = app.state()
    assert state["albums"] == []
    assert all(item["album_ids"] == [] for item in state["items"])
    assert first_path.exists() and second_path.exists()


def test_sidecar_first_import_and_metadata_survive_server_rebuild(app):
    first = app.image("带来源.png")
    app.image("另一版本.png")
    Path(str(first) + ".json").write_text(
        json.dumps({"title": "初始标题", "tags": ["侧车标签"], "version_label": "原图", "notes": "生成备注", "source": "https://example.com/art/1"}, ensure_ascii=False),
        encoding="utf-8",
    )
    state = app.imported(2)
    item = by_filename(state)["带来源.png"]
    assert item["title"] == "初始标题"
    assert item["tags"] == ["侧车标签"]
    assert item["source"] == "https://example.com/art/1"
    _, album = app.post("/api/albums", {"name": "保存后重启"})
    ids = [value["id"] for value in state["items"]]
    app.post("/api/groups", {"ids": ids})
    app.post("/api/items/update", {"ids": [item["id"]], "favorite": True, "title": "手动新标题", "tags": ["用户标签"], "album_ids": [album["id"]]})
    before = app.state()
    old_token = app.token
    app.restart()
    after = app.imported(2)
    assert app.token != old_token
    assert {value["id"] for value in after["items"]} == set(ids)
    assert after["albums"] == before["albums"]
    assert after["history"] == []
    persisted = by_filename(after)["带来源.png"]
    assert persisted["title"] == "手动新标题"
    assert persisted["tags"] == ["用户标签"]
    assert persisted["favorite"] is True
    assert persisted["album_ids"] == [album["id"]]
    assert persisted["group_id"] == by_filename(before)["带来源.png"]["group_id"]
    assert persisted["source"] == "https://example.com/art/1"


def test_folder_lifecycle_and_invalid_path_never_delete_images(app):
    state = app.state()
    initial_folder = state["folders"][0]["id"]
    status, data = app.post("/api/folders", {"path": str(app.root / "does-not-exist")}, expected=None)
    assert_json_error(status, data)
    assert len(app.state()["folders"]) == 1
    secondary = app.root / "another library"
    secondary.mkdir()
    secondary_image = secondary / "new.png"
    Image.new("RGB", (100, 80), (20, 100, 180)).save(secondary_image)
    app.post("/api/folders", {"path": str(secondary)})
    state = app.imported(1)
    assert len(state["folders"]) == 2
    folder = next(folder for folder in state["folders"] if folder["id"] != initial_folder)
    app.post("/api/folders/remove", {"id": folder["id"]})
    assert all(entry["id"] != folder["id"] for entry in app.state()["folders"])
    assert secondary_image.is_file()


def test_missing_file_is_flagged_and_metadata_survives_return(app):
    path = app.image("temporarily-absent.png")
    item = app.imported(1)["items"][0]
    app.post("/api/items/update", {"ids": [item["id"]], "favorite": True, "tags": ["保留"]})
    path.unlink()
    missing = app.until(lambda state: state["items"][0]["missing"])
    assert len(missing["items"]) == 1
    assert missing["items"][0]["id"] == item["id"]
    assert missing["items"][0]["favorite"] is True
    status, _, body = app.request("GET", f'/media/{item["id"]}')
    assert_json_error(status, json.loads(body))
    app.image("temporarily-absent.png")
    restored = app.until(lambda state: not state["items"][0]["missing"])["items"][0]
    assert restored["id"] == item["id"]
    assert restored["tags"] == ["保留"]


def test_apply_records_only_success_and_history_survives_restart(app, monkeypatch):
    first_path = app.image("first.png")
    second_path = app.image("second.png", (900, 500))
    items = by_filename(app.imported(2))
    calls = []

    def applied(path, mode, data_dir):
        calls.append((Path(path), mode, Path(data_dir)))

    monkeypatch.setattr(library.windows_integration, "apply_wallpaper", applied)
    app.post("/api/apply", {"id": items["first.png"]["id"], "mode": "fill"})
    first_state = app.state()
    assert len(calls) == 1 and calls[0][0].samefile(first_path)
    assert calls[0][1] == "fill" and calls[0][2] == app.data
    assert len(first_state["history"]) == 1
    assert first_state["current_id"] == items["first.png"]["id"]
    entry = first_state["history"][0]
    assert entry["item_id"] == items["first.png"]["id"]
    assert entry["mode"] == "fill" and entry["applied_at"]
    assert by_filename(first_state)["first.png"]["reviewed"] is True

    def denied(*args):
        raise OSError("模拟系统拒绝设置桌面")

    monkeypatch.setattr(library.windows_integration, "apply_wallpaper", denied)
    status, error = app.post("/api/apply", {"id": items["second.png"]["id"], "mode": "fit"}, expected=None)
    assert_json_error(status, error)
    failed_state = app.state()
    assert failed_state["history"] == first_state["history"]
    assert failed_state["current_id"] == first_state["current_id"]
    assert by_filename(failed_state)["second.png"]["reviewed"] is False

    monkeypatch.setattr(library.windows_integration, "apply_wallpaper", applied)
    app.post("/api/apply", {"id": items["second.png"]["id"], "mode": "fit"})
    assert len(calls) == 2 and calls[1][0].samefile(second_path)
    recorded = app.state()
    assert [entry["item_id"] for entry in recorded["history"]] == [items["second.png"]["id"], items["first.png"]["id"]]
    app.restart()
    restored = app.imported(2)
    assert restored["history"] == recorded["history"]
    assert restored["current_id"] == items["second.png"]["id"]


@pytest.mark.parametrize(
    "token,headers",
    [
        (False, {}),
        (True, {"X-App-Token": "incorrect-token"}),
        (True, {"Origin": "https://untrusted.example"}),
        (True, {"Origin": "null"}),
        (True, {"Host": "untrusted.example"}),
        (True, {"Content-Type": "text/plain"}),
    ],
)
def test_mutations_reject_invalid_token_origin_host_and_content_type(app, token, headers):
    status, data = app.post("/api/albums", {"name": "must not be created"}, token=token, extra_headers=headers, expected=None)
    assert_json_error(status, data)
    assert app.state()["albums"] == []


def test_static_and_media_access_cannot_escape_public_paths(app):
    status, _, body = app.request("GET", "/assets/allowed.txt")
    assert status == 200 and body == b"public asset"
    for path in (
        "/../secret.txt",
        "/%2e%2e/secret.txt",
        "/assets/../../secret.txt",
        "/assets/%2e%2e/%2e%2e/secret.txt",
        "/assets/%2e%2e%5c%2e%2e%5csecret.txt",
        "/media/../../secret.txt",
        "/media/does-not-exist",
    ):
        status, _, body = app.request("GET", path)
        assert 400 <= status < 500, (path, status)
        assert b"PRIVATE_ACCEPTANCE_SENTINEL" not in body


def test_malformed_json_and_unknown_item_return_readable_error(app):
    status, _, body = app.request(
        "POST", "/api/albums", b'{"name":',
        {"Content-Type": "application/json", "X-App-Token": app.token, "Origin": app.origin},
    )
    assert_json_error(status, json.loads(body))
    status, data = app.post("/api/apply", {"id": "missing-id", "mode": "fill"}, expected=None)
    assert_json_error(status, data)
    assert app.state()["history"] == []
    assert app.state()["current_id"] is None
