from __future__ import annotations

import concurrent.futures
import http.client
import json
import os
from pathlib import Path
import sys
import threading

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import library as library_module
from library import Library
import server as server_module


def picture(path: Path, color="skyblue", size=(960, 540)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path)
    return path


@pytest.fixture
def library(tmp_path):
    folder = tmp_path / "壁纸"
    folder.mkdir()
    instance = Library(tmp_path / "data", folder)
    yield instance, folder
    instance.close()


def ingest(instance):
    instance.scan()
    instance.scan()
    return instance.state()["items"]


def test_stable_ingestion_real_dimensions_thumbnail_nested_and_corrupt(library):
    instance, folder = library
    picture(folder / "nested" / "image-4k.png", size=(800, 450))
    (folder / "incomplete.png").write_bytes(b"not-yet-an-image")
    instance.scan()
    assert instance.state()["items"] == []
    instance.scan()
    state = instance.state()
    assert len(state["items"]) == 1
    item = state["items"][0]
    assert (item["width"], item["height"]) == (800, 450)
    assert item["format"] == "PNG"
    with Image.open(instance.media_path(item["id"], True)) as thumbnail:
        assert thumbnail.size == (640, 360)
    assert "无法读取" in state["scan"]["error"]
    picture(folder / "incomplete.png", size=(400, 700))
    assert len(ingest(instance)) == 2
    assert instance.state()["scan"]["error"] is None


def test_changed_file_needs_stability_and_keeps_user_metadata(library):
    instance, folder = library
    file = picture(folder / "item.png")
    item = ingest(instance)[0]
    album = instance.add_album("雨天")
    instance.update_items({"ids": [item["id"]], "favorite": True, "tags": ["蕾姆"],
                           "album_ids": [album["id"]], "title": "我的名字"})
    picture(file, "pink", (1200, 800))
    instance.scan()
    assert instance.state()["items"][0]["width"] == 960
    instance.scan()
    changed = instance.state()["items"][0]
    assert changed["width"] == 1200
    assert changed["title"] == "我的名字"
    assert changed["favorite"] and changed["tags"] == ["蕾姆"]
    assert changed["album_ids"] == [album["id"]]
    assert changed["id"] == item["id"]


def test_file_modified_during_decode_is_not_published(library, monkeypatch):
    instance, folder = library
    file = picture(folder / "racing.png")
    instance.scan()
    original_open = library_module.Image.open
    calls = 0
    def racing_open(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            picture(file, "pink", (1500, 900))
        return original_open(*args, **kwargs)
    monkeypatch.setattr(library_module.Image, "open", racing_open)
    instance.scan()
    assert instance.state()["items"] == []
    monkeypatch.setattr(library_module.Image, "open", original_open)
    assert ingest(instance)[0]["width"] == 1500


def test_sidecar_first_import_only_and_manual_groups(library):
    instance, folder = library
    first = picture(folder / "one.png")
    second = picture(folder / "one-4k.png")
    for file, label in ((first, "原图"), (second, "高清版")):
        Path(str(file) + ".json").write_text(json.dumps({"title": "等雨停", "group": "rain",
            "version_label": label, "tags": ["雨天"], "notes": "处理记录", "source": "https://example.com"}), encoding="utf-8")
    items = ingest(instance)
    assert items[0]["group_id"] == items[1]["group_id"]
    assert items[0]["group_id"].startswith("sidecar-")
    instance.update_items({"ids": [items[0]["id"]], "tags": ["手动"], "group_id": None})
    picture(Path(items[0]["path"]), "black")
    ingest(instance)
    edited = next(i for i in instance.state()["items"] if i["id"] == items[0]["id"])
    assert edited["tags"] == ["手动"] and edited["group_id"] is None
    group = instance.create_group([i["id"] for i in items], "同一作品")
    assert all(i["group_id"] == group for i in instance.state()["items"])
    with pytest.raises(ValueError):
        instance.create_group([items[0]["id"]])


def test_no_automatic_filename_grouping_and_unsafe_sidecars_ignored(library):
    instance, folder = library
    for name in ("rain.png", "rain-4k.png"):
        file = picture(folder / name)
        Path(str(file) + ".json").write_text('{"tags": "bad", "title": ["bad"], "source": 42}', encoding="utf-8")
    items = ingest(instance)
    assert all(i["group_id"] is None and i["tags"] == [] and i["source"] == "" for i in items)


def test_batch_validation_is_atomic_and_album_delete_is_metadata_only(library):
    instance, folder = library
    for name in ("one.png", "two.png"):
        picture(folder / name)
    items = ingest(instance)
    ids = [i["id"] for i in items]
    album = instance.add_album("收藏集")
    instance.update_items({"ids": ids, "album_ids": [album["id"]], "tags": ["蓝色"], "favorite": True})
    with pytest.raises(ValueError):
        instance.update_items({"ids": ids, "favorite": False, "album_ids": ["invalid"]})
    assert all(i["favorite"] for i in instance.state()["items"])
    with pytest.raises(ValueError):
        instance.update_items({"ids": [ids[0], "invalid"], "favorite": False})
    assert all(i["favorite"] for i in instance.state()["items"])
    instance.update_items({"ids": ids, "reviewed": True})
    assert all(i["tags"] == ["蓝色"] and i["album_ids"] == [album["id"]] for i in instance.state()["items"])
    instance.delete_album(album["id"])
    assert all(i["album_ids"] == [] and Path(i["path"]).exists() for i in instance.state()["items"])


def test_missing_file_and_unwatch_preserve_metadata(library):
    instance, folder = library
    file = picture(folder / "one.png")
    item = ingest(instance)[0]
    folder_id = instance.state()["folders"][0]["id"]
    instance.remove_folder(folder_id)
    picture(folder / "two.png")
    assert len(ingest(instance)) == 1
    assert file.exists()
    file.rename(folder / "moved.png")
    instance.scan()
    assert instance.state()["items"][0]["missing"]
    with pytest.raises(FileNotFoundError):
        instance.media_path(item["id"])


def test_apply_records_only_success_and_serializes_concurrent_calls(library, monkeypatch):
    instance, folder = library
    picture(folder / "one.png")
    item = ingest(instance)[0]
    def failure(*args):
        raise OSError("simulated Windows failure")
    monkeypatch.setattr(library_module.windows_integration, "apply_wallpaper", failure)
    with pytest.raises(OSError):
        instance.apply(item["id"], "fill")
    state = instance.state()
    assert state["history"] == [] and state["current_id"] is None and not state["items"][0]["reviewed"]
    calls = []
    monkeypatch.setattr(library_module.windows_integration, "apply_wallpaper", lambda *args: calls.append(args))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        list(executor.map(lambda mode: instance.apply(item["id"], mode), ["fill", "fit", "center"]))
    state = instance.state()
    assert len(calls) == len(state["history"]) == 3
    assert state["current_id"] == item["id"] and state["items"][0]["reviewed"]
    with pytest.raises(ValueError):
        instance.apply(item["id"], "invalid")
    assert len(calls) == 3


def test_recycle_partial_failure_retains_failed_file_and_history(library, monkeypatch, tmp_path):
    instance, folder = library
    for name in ("one.png", "two.png"):
        picture(folder / name)
    items = ingest(instance)
    ids = [i["id"] for i in items]
    monkeypatch.setattr(library_module.windows_integration, "apply_wallpaper", lambda *a: None)
    instance.apply(ids[0], "fill")
    def fake_recycle(path):
        if path == items[1]["path"]:
            raise OSError("no recycle bin")
        Path(path).rename(tmp_path / "recycled.png")
    monkeypatch.setattr(library_module, "send2trash", fake_recycle)
    result = instance.trash(ids)
    assert result["trashed"] == [ids[0]] and len(result["errors"]) == 1
    assert [i["id"] for i in instance.state()["items"]] == [ids[1]]
    assert Path(items[1]["path"]).exists()
    assert len(instance.state()["history"]) == 1
    ingest(instance)
    assert len(instance.state()["items"]) == 1


def test_metadata_persists_after_restart(tmp_path):
    folder = tmp_path / "images"
    picture(folder / "one.png")
    instance = Library(tmp_path / "data", folder)
    item = ingest(instance)[0]
    instance.update_items({"ids": [item["id"]], "favorite": True, "notes": "保存好啦"})
    instance.close()
    reopened = Library(tmp_path / "data")
    try:
        loaded = reopened.state()["items"][0]
        assert loaded["favorite"] and loaded["notes"] == "保存好啦" and loaded["id"] == item["id"]
    finally:
        reopened.close()


def test_removed_seed_folder_stays_removed_after_restart(tmp_path):
    folder = tmp_path / "images"
    folder.mkdir()
    instance = Library(tmp_path / "data", folder)
    instance.remove_folder(instance.state()["folders"][0]["id"])
    instance.close()
    reopened = Library(tmp_path / "data", folder)
    try:
        assert reopened.state()["folders"] == []
    finally:
        reopened.close()


def test_filename_case_preserved_and_tiff_preview_keeps_original(library):
    instance, folder = library
    picture(folder / "Portrait-HQ.TIFF", size=(1000, 600))
    item = ingest(instance)[0]
    assert item["filename"] == "Portrait-HQ.TIFF" and item["title"] == "Portrait-HQ"
    original = instance.media_path(item["id"])
    preview = instance.media_path(item["id"], browser_preview=True)
    assert original.suffix.lower() == ".tiff" and preview.suffix == ".png"
    assert original.exists()
    with Image.open(preview) as decoded:
        assert decoded.format == "PNG" and decoded.size == (1000, 600)


@pytest.fixture
def http_app(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text('<html><head><meta name="api-token" content="__API_TOKEN__"></head></html>')
    (tmp_path / "secret.txt").write_text("never serve this")
    folder = tmp_path / "images"
    picture(folder / "one.png")
    app = server_module.create_server(tmp_path, tmp_path / "data", folder)
    # Stable scan before requests, with the background scanner serialized by scan_lock.
    with app.library.scan_lock:
        pass
    ingest(app.library)
    thread = threading.Thread(target=app.serve_forever, daemon=True)
    thread.start()
    assert app.serving.wait(2)
    yield app
    app.close()
    thread.join(2)
    assert not thread.is_alive()


def request(app, method, path, payload=None, headers=None, raw=None):
    connection = http.client.HTTPConnection("127.0.0.1", app.server_address[1], timeout=3)
    request_headers = {"Content-Type": "application/json", "X-App-Token": app.token}
    if headers:
        request_headers.update(headers)
    body = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
    connection.request(method, path, body=body, headers=request_headers)
    response = connection.getresponse()
    result = (response.status, response.read(), dict(response.getheaders()))
    connection.close()
    return result


def test_http_state_static_token_media_and_security(http_app):
    status, body, headers = request(http_app, "GET", "/")
    assert status == 200 and http_app.token.encode() in body and b"__API_TOKEN__" not in body
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    status, body, _ = request(http_app, "GET", "/api/state")
    state = json.loads(body)
    assert status == 200 and len(state["items"]) == 1
    item_id = state["items"][0]["id"]
    assert request(http_app, "GET", f"/media/{item_id}?thumb=1")[0] == 200
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt", "/media/../secret.txt"):
        assert request(http_app, "GET", path)[0] == 404
    assert request(http_app, "POST", "/api/albums", {"name": "a"}, {"X-App-Token": "wrong"})[0] == 403
    assert request(http_app, "POST", "/api/albums", {"name": "a"}, {"Origin": "https://evil.example"})[0] == 403
    for _ in range(5):
        status, body, _ = request(http_app, "POST", "/api/albums", {"name": "被拒绝的操作"}, {"Origin": "null"})
        assert status == 403 and "拒绝" in json.loads(body)["error"]
    assert request(http_app, "GET", "/api/state", headers={"Host": "evil.example"})[0] == 403
    assert request(http_app, "POST", "/api/scan", {}, {"Content-Type": "text/plain"})[0] == 415
    status, body, _ = request(http_app, "POST", "/api/scan", raw=b"{")
    assert status == 400 and "有效的 JSON" in json.loads(body)["error"]
    assert request(http_app, "POST", "/api/scan", raw=b"[]")[0] == 400
    assert request(http_app, "POST", "/api/items/update", {"ids": [item_id], "favorite": "yes"})[0] == 400
    assert request(http_app, "POST", "/api/folders/remove", {"id": []})[0] == 400
    assert request(http_app, "GET", "/api/state")[2].get("Access-Control-Allow-Origin") is None


def test_http_crud_apply_failure_is_visible_and_readers_can_overlap(http_app, monkeypatch):
    app = http_app
    item = app.library.state()["items"][0]
    status, body, _ = request(app, "POST", "/api/albums", {"name": "夜空"})
    album = json.loads(body)
    assert status == 200
    assert request(app, "POST", "/api/items/update", {"ids": [item["id"]], "album_ids": [album["id"]], "favorite": True})[0] == 200
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(lambda _: request(app, "GET", "/api/state"), range(12)))
    assert all(r[0] == 200 and json.loads(r[1])["stats"]["favorites"] == 1 for r in results)
    def fail(*args):
        raise OSError("simulated")
    monkeypatch.setattr(library_module.windows_integration, "apply_wallpaper", fail)
    status, body, _ = request(app, "POST", "/api/apply", {"id": item["id"], "mode": "fill"})
    assert status == 500 and json.loads(body)["error"]
    assert app.library.state()["history"] == []
