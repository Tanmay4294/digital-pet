import pytest
from PySide6.QtWidgets import QApplication

from app.animation import WIFI_SHAPE, ring_positions, ring_count
from app.states import State
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_wp13_offline_look_around_and_reconnect_burst(qapp, tmp_path):
    assert len(WIFI_SHAPE) == 5 and all(len(r) == 7 for r in WIFI_SHAPE)

    w = PetWindow(settings_path=tmp_path / 'settings.json')
    w.state = State.OFFLINE
    start_dir = w.look_direction
    w.advance_offline(0.85)
    assert w.look_direction == -start_dir

    w.confetti_particles.clear()
    w.transition_state(State.OFFLINE, State.WALK)
    assert w.wifi_rebuild_timer == 0.75
    assert len(w.confetti_particles) == 16
    assert w.speech_bubble is not None
    assert w.speech_bubble.text == 'Back online!'
    w.close()


def test_wp14_ring_count_and_orbit_ellipse(qapp, tmp_path):
    assert ring_count(1.0, 10) == 10
    assert ring_count(0.5, 10) == 5
    assert ring_count(0.05, 10) == 1
    assert ring_count(0.0, 10) == 0

    pts = ring_positions(10, 0.0, cx=100.0, cy=50.0, rx=54.0, ry=14.4)
    assert len(pts) == 10
    assert pytest.approx(pts[0][0]) == 154.0
    assert pytest.approx(pts[0][1]) == 50.0

    w = PetWindow(settings_path=tmp_path / 'settings.json')
    p0 = w.ring_phase
    w.update_physics(0.1)
    assert pytest.approx(w.ring_phase - p0) == 0.15
    w.close()
