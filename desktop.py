"""Native Windows entry point for the local Rem wallpaper gallery."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

WINDOW_TITLE = '蕾姆壁纸馆 · REM WALLPAPER'


def activate_existing(data_dir: Path, timeout=10):
    """Restore the owner's window, including a launch still creating its UI."""
    from ctypes import wintypes
    user = ctypes.WinDLL('user32', use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.IsIconic.argtypes = [wintypes.HWND]
    user.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    user.SetForegroundWindow.argtypes = [wintypes.HWND]
    deadline = time.monotonic() + timeout
    while True:
        try:
            owner = int((data_dir / 'window-owner.pid').read_text())
        except (OSError, ValueError):
            owner = None  # Compatibility with the previously released executable.
        found = []

        @callback_type
        def visit(hwnd, _):
            pid = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            title = ctypes.create_unicode_buffer(256)
            user.GetWindowTextW(hwnd, title, len(title))
            if title.value == WINDOW_TITLE and (owner is None or pid.value == owner):
                found.append(hwnd)
                return False
            return True

        user.EnumWindows(visit, 0)
        if found:
            hwnd = found[0]
            # SW_RESTORE only when minimized, preserving maximized windows.
            user.ShowWindowAsync(hwnd, 9 if user.IsIconic(hwnd) else 5)
            user.SetForegroundWindow(hwnd)
            return True
        if time.monotonic() >= deadline:
            logging.warning('Existing gallery did not create a window within the activation timeout')
            return False
        time.sleep(.1)


def locations():
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS), Path(sys.executable).resolve().parent
    root = Path(__file__).resolve().parent
    return root, root


class DesktopBridge:
    def __init__(self):
        self._window = None

    def choose_folder(self):
        import webview
        result = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return str(result[0]) if result else None

    def copy_text(self, text):
        if not isinstance(text, str) or len(text) > 32768:
            raise ValueError('复制内容过长')
        # The clipboard is handled by the UI when available; this Windows fallback
        # also works in WebView2 sessions without clipboard permission.
        if os.name != 'nt':
            raise RuntimeError('当前系统不支持此剪贴板操作')
        from ctypes import wintypes
        user = ctypes.WinDLL('user32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel.GlobalLock.restype = ctypes.c_void_p
        kernel.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel.GlobalFree.argtypes = [wintypes.HGLOBAL]
        user.OpenClipboard.argtypes = [wintypes.HWND]
        user.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user.SetClipboardData.restype = wintypes.HANDLE
        payload = (text + '\0').encode('utf-16-le')
        handle = kernel.GlobalAlloc(0x0002, len(payload))
        if not handle:
            raise OSError('无法分配剪贴板内存')
        transferred = False
        try:
            pointer = kernel.GlobalLock(handle)
            if not pointer:
                raise OSError('无法写入剪贴板')
            ctypes.memmove(pointer, payload, len(payload))
            kernel.GlobalUnlock(handle)
            if not user.OpenClipboard(None):
                raise OSError('剪贴板正忙，请稍后重试')
            try:
                user.EmptyClipboard()
                if not user.SetClipboardData(13, handle):
                    raise OSError('复制失败，请重试')
                transferred = True
            finally:
                user.CloseClipboard()
        finally:
            if not transferred:
                kernel.GlobalFree(handle)
        return {'ok': True}


def singleton(app_dir: Path):
    if os.name != 'nt':
        return None, False
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    key = hashlib.sha256(str(app_dir.resolve()).lower().encode()).hexdigest()[:20]
    handle = kernel.CreateMutexW(None, False, 'Local\\RemWallpaper_' + key)
    return handle, ctypes.get_last_error() == 183


def _resolve_writable_data_dir(preferred: Path) -> Path:
    """Use preferred data_dir if writable; otherwise fall back to LocalAppData."""
    for candidate in (
        preferred,
        Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'RemWallpaper' / 'data',
    ):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / '.write-probe'
            probe.write_text('ok', encoding='utf-8')
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue
    return preferred


def _probe_active_url(data_dir: Path) -> str | None:
    try:
        url = (data_dir / 'active-url.txt').read_text(encoding='utf-8').strip()
    except OSError:
        return None
    if not url.startswith('http://127.0.0.1:'):
        return None
    try:
        with urllib.request.urlopen(url + '/api/state', timeout=1.2) as resp:
            if resp.status == 200:
                return url
    except Exception:
        return None
    return None


def _find_chromium_browser() -> Path | None:
    candidates = []
    for env_name in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA'):
        base = os.environ.get(env_name)
        if not base:
            continue
        b = Path(base)
        candidates.extend([
            b / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe',
            b / 'Google' / 'Chrome' / 'Application' / 'chrome.exe',
        ])
    for path in candidates:
        if path.is_file():
            return path
    return None


def _run_browser_fallback(url: str, data_dir: Path) -> None:
    """Open gallery in a dedicated Edge/Chrome app window (or default browser) when WebView2 is unavailable."""
    browser = _find_chromium_browser()
    if browser is not None:
        profile_dir = data_dir / 'browser-app-profile'
        profile_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            str(browser),
            f'--app={url}',
            '--window-size=1440,940',
            f'--user-data-dir={profile_dir}',
            '--no-first-run',
            '--no-default-browser-check',
        ]
        logging.info('Launching Chromium app-mode fallback: %s', browser)
        proc = subprocess.Popen(cmd)
        proc.wait()
        return

    logging.info('Launching system default browser fallback: %s', url)
    webbrowser.open(url)
    # Keep loopback server alive while user browses in default browser.
    try:
        if os.name == 'nt':
            ctypes.windll.user32.MessageBoxW(
                None,
                f'已在默认浏览器中打开蕾姆壁纸馆：\n{url}\n\n使用完毕后点击“确定”即可关闭本地图库服务。',
                WINDOW_TITLE,
                0x40,
            )
        else:
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass


def main():
    parser = argparse.ArgumentParser(description='蕾姆壁纸馆')
    parser.add_argument('--port', type=int, default=18766)
    parser.add_argument('--debug', action='store_true')
    parser.add_argument('--browser', action='store_true', help='使用浏览器独立应用窗口启动')
    parser.add_argument('--data-dir', type=Path)
    parser.add_argument('--library-dir', type=Path)
    args = parser.parse_args()
    resource_dir, app_dir = locations()
    preferred_data_dir = args.data_dir or app_dir / 'data'
    data_dir = _resolve_writable_data_dir(preferred_data_dir)
    try:
        logging.basicConfig(filename=str(data_dir / 'desktop.log'), level=logging.INFO,
                            format='%(asctime)s %(levelname)s %(message)s', encoding='utf-8')
    except OSError:
        logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

    mutex, existing = singleton(data_dir)
    if existing:
        try:
            activated = activate_existing(data_dir, timeout=2.5)
            if not activated:
                active_url = _probe_active_url(data_dir)
                if active_url:
                    webbrowser.open(active_url)
        finally:
            if mutex:
                kernel = ctypes.WinDLL('kernel32', use_last_error=True)
                kernel.CloseHandle.argtypes = [ctypes.c_void_p]
                kernel.CloseHandle(mutex)
        return

    httpd = None
    try:
        (data_dir / 'window-owner.pid').write_text(str(os.getpid()), encoding='utf-8')
        from server import create_server

        library_dir = args.library_dir or app_dir / '壁纸'
        if not library_dir.exists():
            try:
                library_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                library_dir = data_dir / '壁纸'
                library_dir.mkdir(parents=True, exist_ok=True)

        try:
            httpd = create_server(resource_dir, data_dir, library_dir, args.port)
        except OSError:
            if args.port == 0:
                raise
            logging.info('Preferred local port unavailable, selecting a free port')
            httpd = create_server(resource_dir, data_dir, library_dir, 0)

        url = f'http://127.0.0.1:{httpd.server_address[1]}'
        (data_dir / 'active-url.txt').write_text(url, encoding='utf-8')
        threading.Thread(target=httpd.serve_forever, daemon=True, name='gallery-http').start()

        if args.browser:
            _run_browser_fallback(url, data_dir)
            return

        webview_ok = False
        try:
            import webview
            bridge = DesktopBridge()
            bridge._window = webview.create_window(
                WINDOW_TITLE,
                url,
                js_api=bridge, width=1440, height=940, min_size=(800, 600),
                background_color='#edf6fa', text_select=True,
            )
            webview.settings['ALLOW_FILE_URLS'] = False
            if os.name == 'nt':
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Rem.Wallpaper.Gallery')
            icon_path = resource_dir / 'app_icon.ico'
            webview.start(gui='edgechromium', debug=args.debug, private_mode=False,
                          storage_path=str(data_dir / 'webview'),
                          icon=str(icon_path) if icon_path.is_file() else None)
            webview_ok = True
        except Exception as webview_exc:
            logging.warning('Native WebView2 startup failed (%s); falling back to browser app mode', webview_exc)

        if not webview_ok:
            _run_browser_fallback(url, data_dir)
    except Exception as exc:
        logging.exception('Gallery startup failed')
        message = f'启动失败：{exc}\n\n详细日志：{data_dir / "desktop.log"}\n可尝试右键解压压缩包后双击 RemWallpaper.exe。'
        if os.name == 'nt':
            ctypes.windll.user32.MessageBoxW(None, message, '蕾姆壁纸馆', 0x10)
        else:
            print(message, file=sys.stderr)
        raise
    finally:
        (data_dir / 'window-owner.pid').unlink(missing_ok=True)
        (data_dir / 'active-url.txt').unlink(missing_ok=True)
        if httpd is not None:
            httpd.close()
        if mutex:
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel.CloseHandle(mutex)


if __name__ == '__main__':
    main()
