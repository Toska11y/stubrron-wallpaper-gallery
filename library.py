"""Local wallpaper library, with stable-file ingestion and durable user metadata."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import sqlite3
import threading
import time
import uuid
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError
from send2trash import send2trash

import windows_integration

LOG = logging.getLogger(__name__)
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def identifier() -> str:
    return uuid.uuid4().hex


def path_key(path: Path) -> str:
    return os.path.normcase(str(path.resolve()))


def text_value(value, label: str, maximum: int = 2000) -> str:
    if not isinstance(value, str) or len(value) > maximum:
        raise ValueError(f"{label}必须是文字，且长度不能超过 {maximum} 个字符。")
    return value.strip()


def strings(value, label: str, maximum: int = 100) -> list[str]:
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError(f"{label}必须是列表，最多 {maximum} 项。")
    result = []
    for item in value:
        item = text_value(item, label, 200)
        if item and item not in result:
            result.append(item)
    return result


class Library:
    def __init__(self, data_dir: Path, library_dir: Path | None = None, scan_interval: float = 3.0):
        self.data_dir = Path(data_dir).resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.thumbnail_dir = self.data_dir / "thumbnails"
        self.thumbnail_dir.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.scan_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.wake_event = threading.Event()
        self.scan_interval = scan_interval
        self.thread = None
        self.closed = False
        self.observed = {}
        self.scan_status = {"running": False, "last_scan": None, "error": None}
        self.db = sqlite3.connect(self.data_dir / "library.sqlite3", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS folders(id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL);
            CREATE TABLE IF NOT EXISTS albums(id TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS groups(id TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS items(
                id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, filename TEXT NOT NULL,
                title TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
                size INTEGER NOT NULL, format TEXT NOT NULL, added_at TEXT NOT NULL,
                modified_at TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
                reviewed INTEGER NOT NULL DEFAULT 0, tags TEXT NOT NULL DEFAULT '[]',
                group_id TEXT, version_label TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
                missing INTEGER NOT NULL DEFAULT 0, trashed INTEGER NOT NULL DEFAULT 0,
                mtime_ns INTEGER NOT NULL, thumb TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS item_albums(
                item_id TEXT REFERENCES items(id) ON DELETE CASCADE,
                album_id TEXT REFERENCES albums(id) ON DELETE CASCADE,
                PRIMARY KEY(item_id, album_id));
            CREATE TABLE IF NOT EXISTS history(
                id TEXT PRIMARY KEY, item_id TEXT NOT NULL, title TEXT NOT NULL,
                applied_at TEXT NOT NULL, mode TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        """)
        self.db.commit()
        if library_dir is not None:
            seed_key = "seed:" + hashlib.sha256(path_key(Path(library_dir)).encode()).hexdigest()
            if self.db.execute("SELECT 1 FROM settings WHERE key=?", (seed_key,)).fetchone() is None:
                # Relocate only a previously seeded, unavailable built-in folder.
                target = Path(path_key(Path(library_dir)))
                for folder in self.db.execute("SELECT * FROM folders").fetchall():
                    old = Path(folder["path"])
                    key = "seed:" + hashlib.sha256(str(old).encode()).hexdigest()
                    if old.name != target.name or old.exists() or not target.is_dir():
                        continue
                    if not self.db.execute("SELECT 1 FROM settings WHERE key=?", (key,)).fetchone():
                        continue
                    rows = [(r, Path(r["path"]).relative_to(old)) for r in
                            self.db.execute("SELECT id,path,size,thumb FROM items")
                            if Path(r["path"]).is_relative_to(old)]
                    matched = [(r, rel) for r, rel in rows if (target / rel).is_file()]
                    if not matched:
                        continue
                    with self.db:
                        for r, rel in matched:
                            thumb = self.thumbnail_dir / Path(r["thumb"]).name
                            self.db.execute("UPDATE items SET path=?,thumb=?,missing=0,mtime_ns=-1 WHERE id=?",
                                            (str(target / rel), str(thumb), r["id"]))
                        self.db.execute("UPDATE folders SET path=? WHERE id=?", (str(target), folder["id"]))
                        self.db.execute("DELETE FROM settings WHERE key=?", (key,))
                    break
                else:
                    self.add_folder(str(library_dir))
                with self.db:
                    self.db.execute("INSERT INTO settings VALUES(?,?)", (seed_key, "1"))

    def start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self._scanner, name="wallpaper-scanner", daemon=True)
            self.thread.start()

    def close(self):
        self.stop_event.set()
        self.wake_event.set()
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=15)
        # Never close SQLite underneath an image scan still in progress.
        with self.scan_lock, self.lock:
            if not self.closed:
                self.db.close()
                self.closed = True

    def _scanner(self):
        while not self.stop_event.is_set():
            self.scan()
            self.wake_event.wait(self.scan_interval)
            self.wake_event.clear()

    def trigger_scan(self):
        self.wake_event.set()

    def add_folder(self, path: str) -> dict:
        raw = text_value(path, "文件夹路径", 32700)
        if not raw:
            raise ValueError("请填写文件夹路径。")
        root = Path(raw).expanduser().resolve()
        if not root.is_dir():
            raise ValueError("该文件夹不存在或无法读取。")
        canonical = path_key(root)
        with self.lock, self.db:
            row = self.db.execute("SELECT id FROM folders WHERE path=?", (canonical,)).fetchone()
            folder_id = row[0] if row else identifier()
            if row is None:
                self.db.execute("INSERT INTO folders VALUES(?,?)", (folder_id, canonical))
        self.trigger_scan()
        return {"id": folder_id, "path": canonical, "exists": True}

    def remove_folder(self, folder_id: str):
        folder_id = text_value(folder_id, "文件夹 ID", 200)
        with self.lock, self.db:
            if not self.db.execute("DELETE FROM folders WHERE id=?", (folder_id,)).rowcount:
                raise ValueError("未找到这个文件夹。")

    def add_album(self, name: str) -> dict:
        name = text_value(name, "专辑名称", 80)
        if not name:
            raise ValueError("专辑名称不能为空。")
        album_id = identifier()
        with self.lock, self.db:
            self.db.execute("INSERT INTO albums VALUES(?,?)", (album_id, name))
        return {"id": album_id, "name": name, "count": 0}

    def delete_album(self, album_id: str):
        album_id = text_value(album_id, "专辑 ID", 200)
        with self.lock, self.db:
            if not self.db.execute("DELETE FROM albums WHERE id=?", (album_id,)).rowcount:
                raise ValueError("未找到这个专辑。")

    def _rows_for_ids(self, ids) -> list:
        ids = strings(ids, "图片 ID", 2000)
        if not ids:
            raise ValueError("请先选择图片。")
        rows = []
        for item_id in ids:
            row = self.db.execute("SELECT * FROM items WHERE id=? AND trashed=0", (item_id,)).fetchone()
            if row is None:
                raise ValueError("部分图片已不存在，请刷新图库后再试。")
            rows.append(row)
        return rows

    def update_items(self, payload: dict):
        fields = {}
        for key in ("favorite", "reviewed"):
            if key in payload:
                if not isinstance(payload[key], bool):
                    raise ValueError("收藏和已查看状态必须是布尔值。")
                fields[key] = int(payload[key])
        for key in ("title", "version_label", "notes", "source"):
            if key in payload:
                fields[key] = text_value(payload[key], key, 8000 if key == "notes" else 2000)
        if "title" in fields and not fields["title"]:
            raise ValueError("图片名称不能为空。")
        if "tags" in payload:
            fields["tags"] = json.dumps(strings(payload["tags"], "标签"), ensure_ascii=False)
        if "group_id" in payload:
            value = payload["group_id"]
            fields["group_id"] = None if value is None else text_value(value, "版本组", 200)
        with self.lock, self.db:
            rows = self._rows_for_ids(payload.get("ids"))
            albums = None
            if "album_ids" in payload:
                albums = strings(payload["album_ids"], "专辑")
                for album_id in albums:
                    if self.db.execute("SELECT 1 FROM albums WHERE id=?", (album_id,)).fetchone() is None:
                        raise ValueError("专辑已不存在，请刷新后重试。")
            if fields.get("group_id"):
                if self.db.execute("SELECT 1 FROM groups WHERE id=?", (fields["group_id"],)).fetchone() is None:
                    raise ValueError("版本组已不存在。")
            for row in rows:
                if fields:
                    sql = "UPDATE items SET " + ",".join(f"{key}=?" for key in fields) + " WHERE id=?"
                    self.db.execute(sql, (*fields.values(), row["id"]))
                if albums is not None:
                    self.db.execute("DELETE FROM item_albums WHERE item_id=?", (row["id"],))
                    self.db.executemany("INSERT INTO item_albums VALUES(?,?)", [(row["id"], aid) for aid in albums])

    def create_group(self, ids: list[str], name: str = "") -> str:
        name = text_value(name, "版本组名称", 200)
        with self.lock, self.db:
            rows = self._rows_for_ids(ids)
            if len(rows) < 2:
                raise ValueError("请至少选择两张图片来关联版本。")
            group_id = identifier()
            self.db.execute("INSERT INTO groups VALUES(?,?)", (group_id, name or rows[0]["title"]))
            self.db.executemany("UPDATE items SET group_id=? WHERE id=?", [(group_id, r["id"]) for r in rows])
        return group_id

    def _walk(self, roots: list[Path]) -> dict:
        found = {}
        for root in roots:
            if not root.is_dir():
                continue
            def walk_error(error):
                raise error
            for directory, subdirs, files in os.walk(root, followlinks=False, onerror=walk_error):
                # Windows junctions and symlinks must not silently import another tree.
                subdirs[:] = [name for name in subdirs if not (Path(directory) / name).is_symlink()
                              and not (hasattr(Path, "is_junction") and (Path(directory) / name).is_junction())
                              and (Path(directory) / name).resolve().is_relative_to(root)]
                for name in files:
                    file = Path(directory) / name
                    if file.suffix.lower() not in EXTENSIONS or file.is_symlink():
                        continue
                    try:
                        resolved = file.resolve()
                        if not resolved.is_relative_to(root):
                            continue
                        stat = resolved.stat()
                        found[path_key(resolved)] = (resolved, (stat.st_size, stat.st_mtime_ns))
                    except OSError:
                        continue
        return found

    def _sidecar(self, path: Path) -> dict:
        sidecar = Path(str(path) + ".json")
        try:
            if sidecar.stat().st_size > 128_000 or sidecar.is_symlink():
                return {}
            content = json.loads(sidecar.read_text(encoding="utf-8-sig"))
            if not isinstance(content, dict):
                return {}
            safe = {}
            for key in ("title", "group", "version_label", "notes", "source"):
                if key in content:
                    try:
                        safe[key] = text_value(content[key], key, 8000 if key == "notes" else 2000)
                    except ValueError:
                        pass
            if "tags" in content:
                try:
                    safe["tags"] = strings(content["tags"], "标签")
                except ValueError:
                    pass
            return safe
        except (OSError, UnicodeError, json.JSONDecodeError):
            return {}

    def _ingest(self, path: Path, signature: tuple):
        canonical = path_key(path)
        with self.lock:
            existing = self.db.execute("SELECT * FROM items WHERE path=?", (canonical,)).fetchone()
            if existing and not existing["trashed"] and (existing["size"], existing["mtime_ns"]) == signature:
                if existing["missing"]:
                    with self.db:
                        self.db.execute("UPDATE items SET missing=0 WHERE id=?", (existing["id"],))
                return
        item_id = existing["id"] if existing else identifier()
        # Signature-specific thumbnails prevent a concurrent reader seeing a partial image.
        digest = hashlib.sha256(f"{canonical}:{signature}".encode()).hexdigest()[:20]
        thumbnail = self.thumbnail_dir / f"{item_id}-{digest}.jpg"
        temporary = thumbnail.with_suffix(".tmp")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as source:
                    source.verify()
                with Image.open(path) as source:
                    image_format = source.format or path.suffix[1:].upper()
                    source.load()  # Reject truncated files before metadata or thumbnail publication.
                    converted = ImageOps.exif_transpose(source)
                    width, height = converted.size
                    converted.thumbnail((640, 640), Image.Resampling.LANCZOS)
                    if converted.mode in ("RGBA", "LA") or (converted.mode == "P" and "transparency" in converted.info):
                        rgba = converted.convert("RGBA")
                        thumb = Image.new("RGB", rgba.size, (238, 243, 248))
                        thumb.paste(rgba, mask=rgba.getchannel("A"))
                    else:
                        thumb = converted.convert("RGB")
                    thumb.save(temporary, format="JPEG", quality=86, optimize=True)
            current = path.stat()
            if (current.st_size, current.st_mtime_ns) != signature:
                return  # The producing process changed the file while Pillow was reading it.
            sidecar = self._sidecar(path) if existing is None else {}
            with self.lock, self.db:
                # Trash/update actions may run while Pillow is outside the database lock.
                latest = self.db.execute("SELECT * FROM items WHERE path=?", (canonical,)).fetchone()
                if latest and latest["trashed"] and (not existing or not existing["trashed"]):
                    return
                if not path.is_file():
                    return
                final_stat = path.stat()
                if (final_stat.st_size, final_stat.st_mtime_ns) != signature:
                    return
                os.replace(temporary, thumbnail)
                modified = datetime.fromtimestamp(signature[1] / 1e9, timezone.utc).isoformat(timespec="milliseconds")
                if latest:
                    self.db.execute("""UPDATE items SET width=?,height=?,size=?,format=?,modified_at=?,
                        mtime_ns=?,thumb=?,missing=0,trashed=0 WHERE id=?""",
                        (width, height, signature[0], image_format, modified, signature[1], str(thumbnail), latest["id"]))
                else:
                    group_id = None
                    if sidecar.get("group"):
                        # Only explicitly supplied sidecar groups are associated, never filenames.
                        group_id = "sidecar-" + hashlib.sha256(sidecar["group"].encode()).hexdigest()[:24]
                        self.db.execute("INSERT OR IGNORE INTO groups VALUES(?,?)", (group_id, sidecar["group"]))
                    self.db.execute("""INSERT INTO items(id,path,filename,title,width,height,size,format,added_at,
                        modified_at,tags,group_id,version_label,notes,source,mtime_ns,thumb)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (item_id, canonical, path.name, sidecar.get("title") or path.stem, width, height,
                         signature[0], image_format, now(), modified, json.dumps(sidecar.get("tags", []), ensure_ascii=False),
                         group_id, sidecar.get("version_label", ""), sidecar.get("notes", ""), sidecar.get("source", ""),
                         signature[1], str(thumbnail)))
        finally:
            temporary.unlink(missing_ok=True)

    def scan(self):
        if not self.scan_lock.acquire(blocking=False):
            return
        try:
            with self.lock:
                if self.closed:
                    return
                self.scan_status["running"] = True
                roots = [Path(row[0]) for row in self.db.execute("SELECT path FROM folders")]
            errors = []
            found = self._walk(roots)
            for canonical, (path, signature) in found.items():
                if self.stop_event.is_set():
                    break
                if self.observed.get(canonical) != signature:
                    continue
                try:
                    self._ingest(path, signature)
                except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError,
                        Image.DecompressionBombWarning) as error:
                    LOG.debug("Skipping unreadable image %s: %s", path, error)
                    errors.append(Path(path).name)
            self.observed = {canonical: signature for canonical, (_, signature) in found.items()}
            with self.lock, self.db:
                rows = self.db.execute("SELECT id,path FROM items WHERE trashed=0").fetchall()
                for row in rows:
                    self.db.execute("UPDATE items SET missing=? WHERE id=?", (int(not Path(row["path"]).is_file()), row["id"]))
                self.scan_status["last_scan"] = now()
                self.scan_status["error"] = (f"有 {len(errors)} 张图片暂时无法读取，文件写入完成后会重试。" if errors else None)
        except Exception:
            LOG.exception("Wallpaper scan failed")
            with self.lock:
                self.scan_status["error"] = "文件夹扫描未完成，请检查目录访问权限后刷新。"
        finally:
            with self.lock:
                self.scan_status["running"] = False
            self.scan_lock.release()

    def set_display_mode(self, mode):
        if mode not in ('fill', 'fit', 'stretch', 'center', 'tile'):
            raise ValueError('无效的桌面显示方式')
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('display_mode',?)", (mode,))
            self.db.commit()

    def state(self) -> dict:
        with self.lock:
            album_map = {}
            for row in self.db.execute("SELECT item_id,album_id FROM item_albums"):
                album_map.setdefault(row[0], []).append(row[1])
            items = []
            for row in self.db.execute("SELECT * FROM items WHERE trashed=0 ORDER BY added_at DESC,filename COLLATE NOCASE"):
                item = dict(row)
                for private in ("trashed", "mtime_ns", "thumb"):
                    item.pop(private)
                for boolean in ("favorite", "reviewed", "missing"):
                    item[boolean] = bool(item[boolean])
                item["tags"] = json.loads(item["tags"])
                item["album_ids"] = album_map.get(item["id"], [])
                items.append(item)
            albums = [dict(row) for row in self.db.execute("""SELECT a.id,a.name,COUNT(i.id) AS count FROM albums a
                LEFT JOIN item_albums ia ON ia.album_id=a.id LEFT JOIN items i ON i.id=ia.item_id AND i.trashed=0
                GROUP BY a.id ORDER BY a.name COLLATE NOCASE""")]
            folders = [{"id": row["id"], "path": row["path"], "exists": Path(row["path"]).is_dir()}
                       for row in self.db.execute("SELECT * FROM folders ORDER BY rowid")]
            history = [dict(row) for row in self.db.execute("SELECT * FROM history ORDER BY rowid DESC LIMIT 300")]
            current = self.db.execute("SELECT value FROM settings WHERE key='current_id'").fetchone()
            mode = self.db.execute("SELECT value FROM settings WHERE key='display_mode'").fetchone()
            return {"items": items, "albums": albums, "folders": folders, "history": history,
                    "stats": {"total": len(items), "favorites": sum(i["favorite"] for i in items),
                              "pending": sum(not i["reviewed"] for i in items)},
                    "scan": dict(self.scan_status), "screen": windows_integration.screen_size(),
                    "current_id": current[0] if current else None,
                    "display_mode": mode[0] if mode else 'fill'}

    def media_path(self, item_id: str, thumbnail: bool = False, browser_preview: bool = False) -> Path:
        with self.lock:
            row = self._rows_for_ids([item_id])[0]
            if row["missing"]:
                raise FileNotFoundError("图片已移动或不存在。")
            path = Path(row["thumb"] if thumbnail else row["path"])
            if thumbnail and (not path.is_file() or path.is_symlink()):
                # Cross-machine relocation: if cached thumbnail path is missing, fall back to original image.
                fallback = Path(row["path"])
                if fallback.is_file() and not fallback.is_symlink():
                    path = fallback
            if not path.is_file() or path.is_symlink():
                raise FileNotFoundError("图片已移动或不存在。")
            if os.path.normcase(str(path.resolve())) != os.path.normcase(str(path.absolute())):
                raise FileNotFoundError("图片路径已改变，请重新添加对应目录。")
            if browser_preview and not thumbnail and path.suffix.lower() in {".tif", ".tiff"}:
                return self._browser_preview(path, row)
            return path

    def _browser_preview(self, source: Path, row) -> Path:
        """TIFF is indexed normally; Chromium receives a lossless full-size PNG."""
        directory = self.data_dir / "previews"
        directory.mkdir(exist_ok=True)
        digest = hashlib.sha256(f"{row['mtime_ns']}:{row['size']}".encode()).hexdigest()[:20]
        target = directory / f"{row['id']}-{digest}.png"
        if target.is_file():
            return target
        temporary = target.with_suffix(".tmp")
        signature = (row["size"], row["mtime_ns"])
        try:
            before = source.stat()
            if (before.st_size, before.st_mtime_ns) != signature:
                raise FileNotFoundError("图片仍在写入，请稍后重试。")
            with Image.open(source) as original:
                original.load()
                converted = ImageOps.exif_transpose(original)
                if converted.mode not in {"RGB", "RGBA", "L", "LA"}:
                    converted = converted.convert("RGBA" if "transparency" in converted.info else "RGB")
                converted.save(temporary, format="PNG")
            after = source.stat()
            if (after.st_size, after.st_mtime_ns) != signature:
                raise FileNotFoundError("图片仍在写入，请稍后重试。")
            os.replace(temporary, target)
            return target
        finally:
            temporary.unlink(missing_ok=True)

    def apply(self, item_id: str, mode: str):
        if mode not in windows_integration.MODES:
            raise ValueError("不支持的壁纸显示方式。")
        with self.lock:
            row = self._rows_for_ids([item_id])[0]
            path = self.media_path(item_id)
            windows_integration.apply_wallpaper(path, mode, self.data_dir)
            with self.db:
                self.db.execute("INSERT INTO history VALUES(?,?,?,?,?)", (identifier(), item_id, row["title"], now(), mode))
                self.db.execute("INSERT OR REPLACE INTO settings VALUES('current_id',?)", (item_id,))
                self.db.execute("UPDATE items SET reviewed=1 WHERE id=?", (item_id,))

    def reveal(self, item_id: str):
        with self.lock:
            windows_integration.reveal_file(self.media_path(item_id))

    def trash(self, ids: list[str]) -> dict:
        trashed, errors = [], []
        with self.lock:
            rows = self._rows_for_ids(ids)  # Validate all IDs before doing any filesystem work.
            for row in rows:
                try:
                    path = self.media_path(row["id"])
                    send2trash(str(path))  # Deliberately no permanent deletion fallback.
                    with self.db:
                        self.db.execute("UPDATE items SET trashed=1,missing=1 WHERE id=?", (row["id"],))
                    self.observed.pop(row["path"], None)
                    trashed.append(row["id"])
                except Exception as error:
                    LOG.warning("Could not recycle %s: %s", row["filename"], error)
                    errors.append({"id": row["id"], "error": "无法移入回收站，请检查文件占用、位置或权限。"})
        return {"ok": not errors, "trashed": trashed, "errors": errors}
