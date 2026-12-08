import pytest
from PySide6.QtWidgets import QApplication

from app.animation import PALETTE
from app.integrations import map_app_prop
from app.states import State
from app.tray import make_cube_icon
from app.window import PetWindow, APP_COLORS


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_wp17_extended_editors_and_app_colors(qapp, tmp_path):
    for proc in ('code.exe', 'windowsterminal.exe', 'pycharm64.exe', 'idea64.exe', 'rider64.exe'):
        assert map_app_prop(proc) == 'laptop'

    w = PetWindow(settings_path=tmp_path / 'settings.json')
    for prop, expected_hex in APP_COLORS.items():
        w.active_app_prop = prop
        w.state = State.WALK
        w.update_physics(0.016)
        assert w.color_ctl.current == expected_hex
    w.close()


def test_wp18_make_cube_icon_and_tray_updates_on_change(qapp, tmp_path):
    icon = make_cube_icon('#ff304f')
    px = icon.pixmap(32, 32).toImage()
    assert px.pixelColor(4, 4).name() == '#ff304f'

    class TrayProbe:
        def __init__(self):
            self.calls = 0
        def setIcon(self, _icon):
            self.calls += 1

    w = PetWindow(settings_path=tmp_path / 'settings.json')
    probe = TrayProbe()
    w.tray = probe

    w.state = State.CPU_PANIC
    w.update_physics(0.016)
    assert w._tray_color == PALETTE['cpu_panic']
    assert probe.calls == 1

    # Same color does not re-set icon
    w.update_physics(0.016)
    assert probe.calls == 1

    # Changing to CHARGING updates icon
    w.state = State.CHARGING
    w.power_color = PALETTE['charging']
    w.update_physics(0.016)
    assert w._tray_color == PALETTE['charging']
    assert probe.calls == 2
    w.close()
