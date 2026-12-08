import random
import time
import pytest
from PySide6.QtWidgets import QApplication

from app.animation import PALETTE
from app.cubes import SHAPE
from app.states import State
from app.timers import time_palette, time_speed_factor
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_wp10_low_battery_drop_droop_bubble_and_rebuild(qapp, tmp_path, monkeypatch):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    expected = sum(ch != '.' for row in SHAPE for ch in row)

    # Keep a surviving ear available for the droop assertion after both random drops.
    monkeypatch.setattr('app.animation.random', random.Random(21))
    w.state = State.LOW_BATTERY
    w.transition_state(State.WALK, State.LOW_BATTERY)
    assert w.speech_bubble is not None
    assert 'Battery low' in w.speech_bubble.text

    # Re-entering within 10 minutes does not spam bubble
    w.speech_bubble = None
    w.enter_low_battery(critical=False)
    assert w.speech_bubble is None

    # Ears droop
    for c in w.cubes:
        c.x, c.y, c.vx, c.vy, c.delay = c.home_x, c.home_y, 0.0, 0.0, 0.0
    for _ in range(10):
        w.advance_low_battery(0.04, critical=True)
    ear = next(c for c in w.cubes if c.home_y == 0)
    assert ear.y > ear.home_y

    # Leaving rebuilds full body
    w.transition_state(State.LOW_BATTERY, State.CHARGING)
    assert w.next_stagger == 'bottom_up'
    assert len([c for c in w.cubes if c.target_alpha > 0.5]) == expected
    w.close()


def test_wp10_full_battery_gold_then_green(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    w.state = State.CHARGING
    w.power_mode = 'full_gold'
    w.full_since = time.monotonic()
    w.update_physics(0.016)
    assert w.color_ctl.current == PALETTE['level_up']

    w.full_since = time.monotonic() - 5.0
    w.update_physics(0.016)
    assert w.color_ctl.current != PALETTE['level_up']
    w.close()


def test_wp11_time_palette_and_speed_factors():
    colors = {time_palette(h) for h in (10, 14, 19, 23)}
    assert len(colors) == 4
    assert time_speed_factor(10) == 1.15
    assert time_speed_factor(14) == 1.0
    assert time_speed_factor(19) == 0.9
    assert time_speed_factor(23) == 0.7
