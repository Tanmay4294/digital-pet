import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from app.animation import PALETTE
from app.colors import normalize_override_color, resolve_display_color
from app.persistence import load_settings
from app.settings import SettingsDialog
from app.states import State
from app.window import PetWindow


@pytest.fixture
def qapp():
    app = QApplication.instance() or QApplication([])
    return app


def test_color_normalization_and_priority():
    assert normalize_override_color("  #aBcD09 ") == "#abcd09"
    assert normalize_override_color("red") == "#20d6c7"
    assert resolve_display_color("#ff0000", False, "#00ff00") == "#ff0000"
    assert resolve_display_color("#ff0000", True, "#00FF00") == "#00ff00"


def test_override_rendering_does_not_mutate_cubes_or_animation(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / "settings.json")
    try:
        window.timer.stop()
        window.fullscreen_poll.stop()
        window.telemetry_timer.stop()
        window.anchor_poll_timer.stop()
        window.stats_timer.stop()
        window.audio_monitor.stop()
        window.typing_monitor.stop()
        window.network_monitor.stop()
        window.download_watcher.stop()
        window.state = State.MUSIC
        window.audio_monitor.is_playing = True
        window.audio_monitor.level = 0.8
        window.audio_monitor.beat = 0.9
        window.audio_monitor.bpm = 128
        window.music_dance_phase = 1.0
        before = [(c.color, c.x, c.y, c.vx, c.vy) for c in window.cubes]
        window.set_color_override(True, "#8A32C8")
        image = QImage(window.size(), QImage.Format_ARGB32)
        image.fill(0)
        window.render(image)
        body = next(c for c in window.cubes if c.kind == "body")
        pixel = image.pixelColor(int(body.x + window.offset_x + 1), int(body.y + window.offset_y + 1))
        assert pixel.name() == "#8a32c8"
        assert [(c.color, c.x, c.y, c.vx, c.vy) for c in window.cubes] == before
        window.update_physics(0.016)
        assert any(c.y != c.home_y for c in window.cubes)
        window.set_color_override(False)
        assert window.display_color(body.color) == body.color
    finally:
        window.close()


def test_settings_live_preview_cancel_and_persistence(qapp, tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    window = PetWindow(settings_path=path)
    original = (window.override_color_enabled, window.override_color)
    dialog = SettingsDialog(window, load_settings(path))
    dialog.chk_override_color.setChecked(True)
    dialog.selected_color = "#f04a82"
    dialog._refresh_color_button()
    dialog._apply_color_preview()
    assert window.override_color_enabled
    assert window.display_color("#000000") == "#f04a82"
    dialog.reject()
    window.set_color_override(*original)
    assert (window.override_color_enabled, window.override_color) == original

    window.set_color_override(True, "#22aa77")
    window.save_current_settings()
    assert load_settings(path)["override_color_enabled"] is True
    restored = PetWindow(settings_path=path)
    try:
        assert restored.override_color_enabled
        assert restored.override_color == "#22aa77"
    finally:
        restored.close()
        window.close()
