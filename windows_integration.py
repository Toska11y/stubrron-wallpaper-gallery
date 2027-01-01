"""Small Windows boundary. Tests replace these functions; they never change the desktop."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import re
import subprocess
import uuid

from PIL import Image, ImageOps


MODES = {"fill": ("10", "0"), "fit": ("6", "0"), "stretch": ("2", "0"),
         "center": ("0", "0"), "tile": ("0", "1")}


def screen_size() -> dict:
    if os.name == "nt":
        try:
            return {"width": ctypes.windll.user32.GetSystemMetrics(0),
                    "height": ctypes.windll.user32.GetSystemMetrics(1)}
        except (AttributeError, OSError):
            pass
    return {"width": 1920, "height": 1080}


def reveal_file(path: Path) -> None:
    if os.name != "nt":
        raise RuntimeError("打开所在位置需要 Windows。")
    if not path.is_file():
        raise FileNotFoundError("图片已移动或不存在。")
    subprocess.Popen(["explorer.exe", "/select,", str(path)])


def apply_wallpaper(path: Path, mode: str, data_dir: Path) -> None:
    """Convert into an app-owned BMP; update Windows only after conversion succeeds."""
    if mode not in MODES:
        raise ValueError("不支持的壁纸显示方式。")
    if os.name != "nt":
        raise RuntimeError("设置桌面壁纸需要 Windows。")
    import winreg

    target_dir = data_dir / "applied"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / (uuid.uuid4().hex + ".bmp")
    try:
        with Image.open(path) as original:
            with ImageOps.exif_transpose(original).convert("RGB") as image:
                image.save(target, "BMP")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0,
                            winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
            previous = {}
            for name in ("WallpaperStyle", "TileWallpaper"):
                try:
                    previous[name] = winreg.QueryValueEx(key, name)
                except FileNotFoundError:
                    previous[name] = None
            try:
                for name, value in zip(previous, MODES[mode]):
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                setter = user32.SystemParametersInfoW
                setter.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
                setter.restype = ctypes.c_bool
                if not setter(0x0014, 0, str(target), 0x0001 | 0x0002):
                    raise ctypes.WinError(ctypes.get_last_error())
            except Exception:
                for name, previous_value in previous.items():
                    try:
                        if previous_value is None:
                            winreg.DeleteValue(key, name)
                        else:
                            winreg.SetValueEx(key, name, 0, previous_value[1], previous_value[0])
                    except OSError:
                        pass
                raise
        # Keep the current conversion and two earlier copies only. This directory
        # is exclusively app-owned; never touch any source image or other names.
        try:
            retained = sorted((file for file in target_dir.iterdir()
                               if re.fullmatch(r"[0-9a-f]{32}\.bmp", file.name)
                               and file.is_file() and not file.is_symlink()
                               and file.resolve().parent == target_dir.resolve()),
                              key=lambda file: file.stat().st_mtime_ns, reverse=True)
            previous = [file for file in retained if file != target]
            for old in previous[2:]:
                old.unlink(missing_ok=True)
        except OSError:
            pass  # Cache cleanup must never turn a successful desktop change into a failure.
    except Exception:
        target.unlink(missing_ok=True)  # Only the newly generated app-owned copy.
        raise
