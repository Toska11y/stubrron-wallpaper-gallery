import ctypes
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop


class Call:
    def __init__(self, fn):
        self.fn = fn

    def __call__(self, *args):
        return self.fn(*args)


@pytest.mark.parametrize('minimized,command', [(True, 9), (False, 5)])
def test_restore_owner_only(tmp_path, monkeypatch, minimized, command):
    (tmp_path / 'window-owner.pid').write_text('42')
    calls = []

    class User:
        EnumWindows = Call(lambda cb, _: [cb(101, 0), cb(102, 0)])
        GetWindowThreadProcessId = Call(lambda hwnd, pid: setattr(pid._obj, 'value', 7 if hwnd == 101 else 42))
        GetWindowTextW = Call(lambda hwnd, text, size: setattr(text, 'value', desktop.WINDOW_TITLE))
        IsIconic = Call(lambda hwnd: minimized)
        ShowWindowAsync = Call(lambda hwnd, mode: calls.append(('show', hwnd, mode)))
        SetForegroundWindow = Call(lambda hwnd: calls.append(('foreground', hwnd)))

    monkeypatch.setattr(ctypes, 'WinDLL', lambda *a, **kw: User())
    assert desktop.activate_existing(tmp_path, timeout=0)
    assert calls == [('show', 102, command), ('foreground', 102)]


def test_missing_window_exits_without_dialog(tmp_path, monkeypatch):
    class User:
        EnumWindows = Call(lambda cb, _: None)
        GetWindowThreadProcessId = Call(lambda *a: None)
        GetWindowTextW = Call(lambda *a: None)
        IsIconic = Call(lambda *a: None)
        ShowWindowAsync = Call(lambda *a: pytest.fail('No window to show'))
        SetForegroundWindow = Call(lambda *a: pytest.fail('No window to focus'))

    monkeypatch.setattr(ctypes, 'WinDLL', lambda *a, **kw: User())
    assert desktop.activate_existing(tmp_path, timeout=0) is False
