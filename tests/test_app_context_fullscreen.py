from unittest.mock import patch
import pytest
from PySide6.QtWidgets import QApplication

from app.integrations import (
    active_process_name,
    map_app_prop,
    foreground_covers_monitor,
)
from app.states import State
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_map_app_prop_and_editable_game_allowlist():
    assert map_app_prop('code.exe') == 'laptop'
    assert map_app_prop('chrome.exe') == 'globe'
    assert map_app_prop('msedge.exe') == 'globe'
    assert map_app_prop('steam.exe') == 'headphones'

    # Unknown app falls back to default (None)
    assert map_app_prop('notepad.exe') is None
    assert map_app_prop('') is None

    # Custom editable game allowlist
    assert map_app_prop('mygame.exe', game_allowlist={'mygame.exe'}) == 'headphones'
    assert map_app_prop('steam.exe', game_allowlist={'mygame.exe'}) is None


def test_active_process_name_safe():
    name = active_process_name()
    assert isinstance(name, str)


def test_foreground_covers_monitor_excludes_maximized_and_shell():
    monitor = (0, 0, 1920, 1080)

    # Shell desktop window excluded
    with patch('app.integrations.win32gui') as mock_gui, \
         patch('app.integrations.win32con') as mock_con:
        mock_con.WS_MAXIMIZE = 0x01000000
        mock_con.WS_CAPTION = 0x00C00000
        mock_gui.IsIconic.return_value = False
        mock_gui.IsWindowVisible.return_value = True
        mock_gui.GetClassName.return_value = 'Progman'
        assert foreground_covers_monitor(monitor, hwnd=123) is False

        # Ordinary maximized window (WS_CAPTION + IsZoomed) is NOT treated as fullscreen
        mock_gui.GetClassName.return_value = 'Notepad'
        mock_gui.GetWindowText.return_value = 'Untitled - Notepad'
        mock_gui.GetWindowLong.return_value = 0x01C00000
        mock_gui.IsZoomed.return_value = True
        mock_gui.GetWindowRect.return_value = (0, 0, 1920, 1080)
        assert foreground_covers_monitor(monitor, hwnd=123) is False

        # True borderless fullscreen (no WS_CAPTION) covering monitor IS fullscreen
        mock_gui.GetWindowLong.return_value = 0
        mock_gui.IsZoomed.return_value = False
        mock_gui.GetWindowRect.return_value = (0, 0, 1920, 1080)
        assert foreground_covers_monitor(monitor, hwnd=123) is True


def test_fullscreen_hide_and_restore_reassemble(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    w.show()
    assert w.isVisible()

    # Transition to HIDDEN
    w.transition_state(State.WALK, State.HIDDEN)
    assert w.isVisible()
    w.state = State.HIDDEN
    w.timer.stop()
    w.update_physics(0.35)
    assert all(0 < c.alpha < 1 for c in w.cubes)
    from PySide6.QtTest import QTest
    QTest.qWait(800)
    assert not w.isVisible()

    # Restore from HIDDEN -> visible + reassemble
    w.transition_state(State.HIDDEN, State.WALK)
    assert w.isVisible()
    assert any(c.x != c.home_x or c.y != c.home_y for c in w.cubes)

    w.close()

def test_fullscreen_monitor_filter():
    from app.integrations import is_fullscreen_active
    with patch('app.integrations.win32gui') as gui, patch('app.integrations.win32api') as api:
        gui.GetForegroundWindow.return_value = 1
        gui.IsIconic.return_value = False
        gui.IsWindowVisible.return_value = True
        gui.GetWindowLong.return_value = 0
        api.MonitorFromWindow.side_effect = lambda hwnd, flags: int(hwnd == 3)
        api.GetMonitorInfo.return_value = {'Monitor': (0, 0, 800, 600)}
        gui.GetWindowRect.return_value = (0, 0, 800, 600)
        assert is_fullscreen_active(2)
        assert not is_fullscreen_active(3)
        gui.GetClassName.return_value = 'Progman'
        assert not is_fullscreen_active(2)
        gui.GetClassName.return_value = 'Editor'
        gui.GetWindowRect.return_value = (20, 40, 300, 300)
        assert not is_fullscreen_active(2)
