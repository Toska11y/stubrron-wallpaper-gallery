import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from library import Library


def test_display_mode_persists_and_rejects_invalid(tmp_path):
    folder = tmp_path / 'images'
    folder.mkdir()
    instance = Library(tmp_path / 'data', folder)
    try:
        instance.set_display_mode('fit')
        with pytest.raises(ValueError):
            instance.set_display_mode('bad')
        assert instance.state()['display_mode'] == 'fit'
    finally:
        instance.close()
    reopened = Library(tmp_path / 'data', folder)
    try:
        assert reopened.state()['display_mode'] == 'fit'
    finally:
        reopened.close()
