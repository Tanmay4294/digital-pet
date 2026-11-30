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
    assert window.width() == 180
    assert window.height() == 160
    assert window.timer.isActive()
    assert window.timer.interval() == 16
    
    # 1.2 Acceptance: Cubes initialized correctly
    assert len(window.cubes) > 0
    assert window.cubes[0].color == '#20d6c7'
    window.close()
