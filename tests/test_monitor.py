import pytest
from PySide6.QtWidgets import QApplication
from app.monitor import idle_seconds
from app.window import PetWindow
from app.states import State
from app.animation import PALETTE, ZParticle

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

def test_idle_seconds_sanity():
    sec = idle_seconds()
    assert isinstance(sec, float)
    assert sec >= 0.0

def test_z_particle_lifecycle():
    z = ZParticle(95.0, 30.0)
    assert z.opacity == 1.0
    alive = z.update(0.5)
    assert alive
    assert z.y < 30.0  # floats upwards
    assert z.x > 95.0  # drifts right
    assert z.opacity < 1.0

    alive = z.update(1.5)
    assert not alive  # expired

def test_window_sleep_and_wake(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr('app.window.time_palette', lambda hour: PALETTE['walk'])
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    assert window.state == State.WALK

    # 1. Trigger SLEEP state via state context (idle >= 300s)
    window.state_context['idle_seconds'] = 300.0
    window.state = State.SLEEP
    window.transition_state(State.WALK, State.SLEEP)

    # Smooth color flow: after ~1.5s of updates, body cubes reach white loaf color
    for _ in range(40):
        window.update_physics(dt=0.04)
    body_cube = next(c for c in window.cubes if c.kind == 'body')
    assert body_cube.color == PALETTE['sleep']

    # Advance sleep animation
    window.advance_sleep(dt=0.9)
    assert len(window.z_particles) > 0
    assert window.z_particles[0].opacity > 0.0

    # 2. Resume input (idle_seconds drops below 300s)
    window.state_context['idle_seconds'] = 0.0
    window.transition_state(State.SLEEP, State.WALK)
    window.state = State.WALK
    assert window.next_stagger == 'from_eyes'
    for _ in range(60):
        window.update_physics(dt=0.04)

    # Cubes restore walk color and Z particles are cleared
    assert body_cube.color == PALETTE['walk']
    assert len(window.z_particles) == 0

    window.close()
