import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from app.window import PetWindow
from app.cubes import make_cubes

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

def test_pet_window_properties(qapp):
    window = PetWindow()
    flags = window.windowFlags()
    
    # 1.1 Acceptance: Transparent outside the cubes; no taskbar icon (Qt.Tool); correct taskbar clearance
    assert bool(flags & Qt.FramelessWindowHint)
    assert bool(flags & Qt.WindowStaysOnTopHint)
    assert bool(flags & Qt.Tool)
    assert window.testAttribute(Qt.WA_TranslucentBackground)
    assert window.width() == window.pet_layout.win_w
    assert window.height() == window.pet_layout.win_h
    assert window.timer.isActive()
    assert window.timer.interval() == 16
    
    # 1.2 Acceptance: Cubes initialized correctly
    assert len(window.cubes) > 0
    assert window.cubes[0].color == '#20d6c7'
    window.close()

def test_face_pixels_across_states(qapp, tmp_path, monkeypatch):
    from PySide6.QtGui import QImage
    from app.states import State
    from app.colors import kind_colors
    window = PetWindow(settings_path=tmp_path / 'face.json')
    try:
        window.set_pet_size(9)
        monkeypatch.setattr('app.renderer.is_late_night', lambda hour: False)
        for cube in window.cubes:
            cube.x, cube.y = cube.home_x, cube.home_y
        eye = next(c for c in window.cubes if c.kind == 'eye')
        x, y = int(eye.x) + window.offset_x, int(eye.y) + window.offset_y
        window.hunger = 100

        def render_image():
            img = QImage(window.size(), QImage.Format_ARGB32_Premultiplied)
            img.fill(0)
            window.render(img)
            return img

        for state in (State.WALK, State.IDLE, State.CHARGING, State.OFFLINE):
            window.state = state
            assert render_image().pixelColor(x, y).name() == '#ffffff'
        window.state = State.SLEEP
        image = render_image()
        assert image.pixelColor(x, y).alpha() == 0
        assert image.pixelColor(x, y + 2).name() == kind_colors(eye.color)['lid']
        window.state = State.WALK
        window.blink_remaining = 0.1
        assert render_image().pixelColor(x, y).alpha() == 0
        window.blink_remaining = 0
        monkeypatch.setattr('app.renderer.is_late_night', lambda hour: True)
        image = render_image()
        assert image.pixelColor(x, y).name() == '#ffffff'
        assert image.pixelColor(x, y + 6).alpha() == 0
    finally:
        window.close()
