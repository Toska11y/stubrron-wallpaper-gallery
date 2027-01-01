"""Loopback-only HTTP bridge for the desktop interface."""
from __future__ import annotations

import argparse
from functools import partial
import http.server
import json
import logging
import mimetypes
from pathlib import Path
import secrets
import threading
from urllib.parse import parse_qs, unquote, urlsplit

from library import Library

LOG = logging.getLogger(__name__)


class LocalServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, library, base_dir):
        super().__init__(address, handler)
        self.library = library
        self.base_dir = Path(base_dir).resolve()
        self.token = secrets.token_urlsafe(32)
        self.serving = threading.Event()
        self.close_lock = threading.Lock()
        self.closed = False

    def serve_forever(self, poll_interval=0.1):
        self.serving.set()
        try:
            super().serve_forever(poll_interval)
        finally:
            self.serving.clear()

    def close(self):
        with self.close_lock:
            if not self.closed:
                if self.serving.is_set():
                    self.shutdown()
                self.server_close()
                self.library.close()
                self.closed = True


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "RemGallery"

    def log_message(self, format, *args):
        LOG.debug(format, *args)

    def _json(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self._send(body, "application/json; charset=utf-8", status)

    def _send(self, body: bytes, mime: str, status=200):
        if self.command == "POST" and status >= 400:
            self._discard_rejected_body()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _discard_rejected_body(self):
        """Avoid Windows resetting a socket that still has a small unread POST.

        This only discards bytes; unauthenticated content is never decoded or
        dispatched. The size cap and short timeout bound malformed/slow clients.
        """
        if getattr(self, "_body_consumed", False):
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if not 0 < length <= 1_000_000:
            return
        previous_timeout = self.connection.gettimeout()
        try:
            self.connection.settimeout(0.25)
            self.rfile.read(length)
        except (OSError, ValueError):
            pass
        finally:
            self._body_consumed = True
            self.connection.settimeout(previous_timeout)

    def _authorized(self, mutation=False) -> bool:
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host", "") not in hosts:
            self._json({"error": "仅允许从本机壁纸馆访问。"}, 403)
            return False
        origin = self.headers.get("Origin")
        if (origin is not None and origin not in {f"http://{h}" for h in hosts}) or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self._json({"error": "已拒绝外部页面的访问。"}, 403)
            return False
        if mutation and not secrets.compare_digest(self.headers.get("X-App-Token", ""), self.server.token):
            self._json({"error": "会话已失效，请重新打开壁纸馆。"}, 403)
            return False
        return True

    def do_GET(self):
        if not self._authorized():
            return
        request = urlsplit(self.path)
        path = unquote(request.path)
        try:
            if path == "/api/state":
                self._json(self.server.library.state())
                return
            if path.startswith("/media/"):
                item_id = path[len("/media/"):]
                if "/" in item_id or not item_id:
                    raise FileNotFoundError("未找到图片。")
                file = self.server.library.media_path(item_id, parse_qs(request.query).get("thumb") == ["1"], browser_preview=True)
                self._send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")
                return
            web = self.server.base_dir / "web"
            relative = "index.html" if path == "/" else path.lstrip("/")
            file = (web / relative).resolve()
            if not file.is_relative_to(web.resolve()) or any(part.startswith(".") for part in Path(relative).parts):
                raise FileNotFoundError("未找到页面。")
            if not (relative in {"index.html", "app.js", "style.css"} or relative.startswith("assets/")) or not file.is_file():
                raise FileNotFoundError("未找到页面。")
            body = file.read_bytes()
            # Windows' MIME registry can report JavaScript as text/plain.  With
            # nosniff enabled that prevents the gallery bundle from executing.
            mime = {
                ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".html": "text/html; charset=utf-8",
                ".json": "application/json; charset=utf-8",
            }.get(file.suffix.lower(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")
            if file.name == "index.html":
                html = body.decode("utf-8").replace("__API_TOKEN__", self.server.token)
                if 'name="api-token"' not in html and "name='api-token'" not in html:
                    html = html.replace("<head>", f'<head><meta name="api-token" content="{self.server.token}">', 1)
                body = html.encode("utf-8")
                mime = "text/html; charset=utf-8"
            self._send(body, mime)
        except (ValueError, FileNotFoundError, OSError):
            self._json({"error": "内容已移动或不存在，请刷新后重试。"}, 404)
        except Exception:
            LOG.exception("GET request failed")
            self._json({"error": "读取失败，请稍后重试。"}, 500)

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        self._body_consumed = False
        if not self._authorized(mutation=True):
            return
        if self.headers.get_content_type() != "application/json":
            self._json({"error": "请求必须使用 JSON 格式。"}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                self._json({"error": "请求内容为空或过大。"}, 413)
                return
            raw_body = self.rfile.read(length)
            self._body_consumed = True
            payload = json.loads(raw_body.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("请求内容必须是 JSON 对象。")
            library = self.server.library
            path = urlsplit(self.path).path
            response = {"ok": True}
            if path == "/api/scan":
                library.trigger_scan()
            elif path == "/api/folders":
                library.add_folder(payload.get("path"))
            elif path == "/api/folders/remove":
                library.remove_folder(payload.get("id"))
            elif path == "/api/albums":
                response = library.add_album(payload.get("name"))
            elif path == "/api/albums/delete":
                library.delete_album(payload.get("id"))
            elif path == "/api/items/update":
                library.update_items(payload)
            elif path == "/api/groups":
                response = {"group_id": library.create_group(payload.get("ids"), payload.get("name", ""))}
            elif path == "/api/preferences":
                library.set_display_mode(payload.get("display_mode"))
            elif path == "/api/apply":
                library.apply(payload.get("id"), payload.get("mode", "fill"))
            elif path == "/api/reveal":
                library.reveal(payload.get("id"))
            elif path == "/api/trash":
                response = library.trash(payload.get("ids"))
            else:
                self._json({"error": "未找到此操作。"}, 404)
                return
            self._json(response)
        except json.JSONDecodeError:
            self._json({"error": "请求内容不是有效的 JSON，请重试。"}, 400)
        except (ValueError, TypeError, UnicodeError) as error:
            self._json({"error": str(error) if isinstance(error, ValueError) else "请求字段格式不正确。"}, 400)
        except FileNotFoundError:
            self._json({"error": "图片已移动或不存在，请刷新后重试。"}, 404)
        except (OSError, RuntimeError):
            LOG.exception("Local desktop operation failed")
            self._json({"error": "操作未完成，请检查文件占用、权限和 Windows 桌面设置后重试。"}, 500)
        except Exception:
            LOG.exception("API request failed")
            self._json({"error": "操作未完成，请稍后重试。"}, 500)

    def do_OPTIONS(self):
        self._json({"error": "不允许跨站访问。"}, 403)


def create_server(base_dir: Path, data_dir: Path | None = None, library_dir: Path | None = None, port: int = 0):
    base_dir = Path(base_dir).resolve()
    if library_dir is None:
        library_dir = base_dir / "壁纸"
        library_dir.mkdir(parents=True, exist_ok=True)
    library = Library(data_dir or base_dir / "data", library_dir)
    try:
        server = LocalServer(("127.0.0.1", port), Handler, library, base_dir)
        library.start()
        return server
    except Exception:
        library.close()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="蕾姆壁纸馆本地服务")
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--library-dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    app = create_server(Path(__file__).parent, args.data_dir, args.library_dir, args.port)
    print(f"蕾姆壁纸馆 http://127.0.0.1:{app.server_address[1]}", flush=True)
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.close()

