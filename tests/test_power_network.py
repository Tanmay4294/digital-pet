import time
from unittest.mock import patch
import pytest
from PySide6.QtWidgets import QApplication

from app.monitor import battery_visual, NetworkDebouncer, NetworkMonitor, is_online
from app.animation import PALETTE, ShedParticle, LightningParticle, apply_assemble
from app.states import State
from app.window import PetWindow

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

def test_battery_visual_states():
    assert battery_visual(None, False) == ('normal', '#20d6c7')
    assert battery_visual(None, True) == ('normal', '#20d6c7')
    assert battery_visual(50, True) == ('charging_fill', '#35df70')
    assert battery_visual(100, True) == ('full_gold', '#ffd05a')
    assert battery_visual(4, False) == ('critical_flash', '#ff273c')
    assert battery_visual(15, False) == ('cube_shed', '#ed3447')
    assert battery_visual(25, False) == ('normal', '#20d6c7')

def test_power_state_animates_once_not_every_tick(qapp):
    window = PetWindow()
    window.last_power_mode = 'normal'

    # Transition from normal -> charging_fill should spawn lightning once
    with patch('app.window.system_snapshot', return_value={'cpu': 10.0, 'ram': 40.0, 'battery': 50.0, 'plugged': True}):
        window.sample_telemetry()
        assert window.power_mode == 'charging_fill'
        assert window.lightning_particle is not None

        # Clear lightning and poll again with same power state: should NOT re-trigger!
        window.lightning_particle = None
        window.sample_telemetry()
        assert window.lightning_particle is None

    # Transition from charging_fill -> cube_shed (<20% unplugged)
    with patch('app.window.system_snapshot', return_value={'cpu': 10.0, 'ram': 40.0, 'battery': 15.0, 'plugged': False}):
        window.sample_telemetry()
        assert window.power_mode == 'cube_shed'
        assert len(window.shed_particles) > 0

        # Clear shed particles and poll again: should NOT re-spawn!
        window.shed_particles.clear()
        window.sample_telemetry()
        assert len(window.shed_particles) == 0

    window.close()


def test_pet_keeps_walking_gait_while_charging(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    window.is_paused = False
    window.state = State.CHARGING
    start_x = window.x()
    start_phase = window.walk_phase
    window.advance_charging(0.1)
    assert window.x() != start_x
    assert window.walk_phase > start_phase
    window.close()

def test_network_debouncer():
    deb = NetworkDebouncer(offline_count=2, online_count=2)
    assert deb.online is True

    # Single drop should not flip offline
    assert deb.update(False) is True
    # Recovery resets consecutive offline count
    assert deb.update(True) is True
    assert deb.update(False) is True
    # Second consecutive failure flips offline
    assert deb.update(False) is False

    # Single online check should not flip back immediately
    assert deb.update(True) is False
    # Second consecutive online check restores online
    assert deb.update(True) is True

def test_network_monitor_worker():
    state = {'ok': False}
    mon = NetworkMonitor(interval=0.05, probe_fn=lambda: state['ok'])
    mon.start()
    time.sleep(0.18)
    assert mon.online is False
    state['ok'] = True
    time.sleep(0.18)
    assert mon.online is True
    mon.stop()

def test_is_online_handles_oserror():
    with patch('socket.create_connection', side_effect=OSError("unreachable")):
        assert is_online() is False

def test_offline_to_online_cyan_rebuild(qapp):
    window = PetWindow()
    window.state = State.OFFLINE
    window.transition_state(State.OFFLINE, State.WALK)

    # Cubes should be restored to cyan walk color and displaced for assemble spring
    assert window.cubes[0].color == PALETTE['walk']
    assert any(c.x != c.home_x or c.y != c.home_y for c in window.cubes)
    window.close()

def test_particle_lifecycles():
    sp = ShedParticle(10.0, 20.0)
    assert sp.update(0.2) is True
    assert sp.y > 20.0  # falls under gravity
    assert sp.update(1.0) is False

    lp = LightningParticle(10.0, 20.0)
    assert lp.update(0.2) is True
    assert lp.y < 20.0  # floats up
    assert lp.update(1.5) is False
