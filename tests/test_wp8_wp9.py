from unittest.mock import patch
import pytest
from PySide6.QtWidgets import QApplication

from app.animation import PALETTE, cpu_jitter_amplitude, apply_shake
from app.cubes import SHAPE, SLEEP_SHAPE, make_cubes
from app.states import State
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_wp8_20_sleep_wake_cycles_preserve_cube_count(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    expected_sleep = sum(ch != '.' for row in SLEEP_SHAPE for ch in row)
    expected_wake = sum(ch != '.' for row in SHAPE for ch in row)

    for _ in range(20):
        w.state = State.SLEEP
        w.transition_state(State.WALK, State.SLEEP)
        visible_sleep = [c for c in w.cubes if c.target_alpha > 0.5]
        assert len(visible_sleep) == expected_sleep
        assert all(c.kind != 'eye' for c in visible_sleep)
        assert any(c.kind == 'lid' for c in visible_sleep)
        assert max(int(c.home_y // w.pet_size) for c in visible_sleep) == 7

        w.state = State.WALK
        w.transition_state(State.SLEEP, State.WALK)
        visible_wake = [c for c in w.cubes if c.target_alpha > 0.5]
        assert len(visible_wake) == expected_wake
        assert len([c for c in visible_wake if c.kind == 'eye']) == 2

    w.close()


def test_wp9_cpu_shake_grows_with_load():
    assert cpu_jitter_amplitude(69.0, 9) == 0.0
    amp_75 = cpu_jitter_amplitude(75.0, 9)
    amp_92 = cpu_jitter_amplitude(92.0, 9)
    amp_100 = cpu_jitter_amplitude(100.0, 9)
    assert 0.0 < amp_75 < amp_92 < amp_100
    assert pytest.approx(amp_100) == 0.22 * 9

    cubes = make_cubes(cell=9)
    apply_shake(cubes, amp_92, dt=0.016)
    assert any(c.x != c.home_x or c.y != c.home_y for c in cubes)


def test_wp9_ram_hysteresis_and_panic_scatter_cooldown(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')

    # RAM hysteresis: on at >= 85, stays on at 84, off below 80
    with patch('app.window.system_snapshot', return_value={'cpu': 10.0, 'ram': 86.0, 'battery': None, 'plugged': False}):
        w.sample_telemetry()
        assert w.is_ram_burden is True

    with patch('app.window.system_snapshot', return_value={'cpu': 10.0, 'ram': 84.0, 'battery': None, 'plugged': False}):
        w.sample_telemetry()
        assert w.is_ram_burden is True

    with patch('app.window.system_snapshot', return_value={'cpu': 10.0, 'ram': 79.0, 'battery': None, 'plugged': False}):
        w.sample_telemetry()
        assert w.is_ram_burden is False

    # Panic at >= 99%: scatter fires once per 1.5s, not every frame
    w.state = State.CPU_PANIC
    w.cpu_val = 100.0
    w.panic_timer = 0.0
    w.advance_panic(0.016)
    assert w.panic_timer > 1.0  # reset to 1.5s

    w.close()
