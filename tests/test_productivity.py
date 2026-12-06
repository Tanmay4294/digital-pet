from datetime import datetime, timedelta, timezone
import pytest
from PySide6.QtWidgets import QApplication

from app.timers import (
    FocusTimer,
    deadline_days,
    deadline_status,
    time_palette,
    is_late_night,
)
from app.animation import FallingStarParticle, PALETTE
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_focus_timer_start_pause_resume_and_complete():
    now = {'t': 1000.0}
    ft = FocusTimer(focus_minutes=25.0, break_minutes=5.0, clock_fn=lambda: now['t'])

    assert ft.seconds_left() == 1500.0
    assert not ft.running
    assert ft.progress() == 1.0

    # Start timer and advance 600s (10 min)
    ft.start()
    assert ft.running
    now['t'] += 600.0
    assert ft.seconds_left() == 900.0
    assert ft.check_completed() is None

    # Pause for 500s: remaining stays at 900s
    ft.pause()
    assert not ft.running
    now['t'] += 500.0
    assert ft.seconds_left() == 900.0

    # Resume and advance past end
    ft.resume()
    assert ft.running
    now['t'] += 900.0
    assert ft.seconds_left() == 0.0
    assert ft.check_completed() == 'focus'
    # Second check does not re-fire
    assert ft.check_completed() is None
    assert not ft.running

    # Start break
    ft.start_break()
    assert ft.mode == 'break'
    assert ft.seconds_left() == 300.0
    now['t'] += 300.0
    assert ft.check_completed() == 'break'


def test_deadline_days_and_status():
    base = datetime(2026, 12, 6, 10, 0, 0)

    past = (base - timedelta(days=2)).isoformat()
    today = base.isoformat()
    soon = (base + timedelta(days=2)).isoformat()
    upcoming = (base + timedelta(days=10)).isoformat()

    assert deadline_days(past, now_dt=base) == -2
    assert deadline_days(today, now_dt=base) == 0
    assert deadline_days(soon, now_dt=base) == 2
    assert deadline_days(upcoming, now_dt=base) == 10

    assert deadline_status(past, now_dt=base) == ('past_due', '#ff304f', -2)
    assert deadline_status(today, now_dt=base) == ('today', '#ff304f', 0)
    assert deadline_status(soon, now_dt=base) == ('soon', '#ff7043', 2)
    assert deadline_status(upcoming, now_dt=base) == ('upcoming', '#ffa726', 10)

    # Timezone-aware ISO datetime
    tz_today = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc).isoformat()
    assert isinstance(deadline_days(tz_today, now_dt=base), int)


def test_time_palette_and_late_night():
    assert time_palette(8) == '#56e6b4'   # morning
    assert time_palette(15) == '#20d6c7'  # afternoon
    assert time_palette(20) == '#a46cdd'  # evening
    assert time_palette(23) == '#3d6b9c'  # night
    assert time_palette(2) == '#3d6b9c'   # night

    assert is_late_night(0) is True
    assert is_late_night(4) is True
    assert is_late_night(5) is False
    assert is_late_night(23) is False


def test_falling_star_particle():
    fs = FallingStarParticle(100.0, 20.0)
    assert fs.update(0.5) is True
    assert fs.x < 100.0
    assert fs.y > 20.0
    assert fs.update(1.0) is False


def test_window_startup_assembly_and_focus_toggle(qapp):
    window = PetWindow()
    # Startup assembly displaces cubes from home positions
    assert any(c.x != c.home_x or c.y != c.home_y for c in window.cubes)

    # Start Pomodoro
    window.start_focus()
    assert window.focus_timer.running
    assert window.state_context.get('focus') is True

    # Pause Pomodoro
    window.start_focus()
    assert not window.focus_timer.running
    assert window.state_context.get('focus') is False

    # Stop Pomodoro
    window.stop_focus()
    assert window.focus_timer.seconds_left() == window.focus_timer.focus_duration

    window.close()


def test_timer_finish_starts_visible_freakout(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    window.trigger_timer_freakout()
    window.timer_freakout_phase = 0.0
    for cube in window.cubes:
        cube.x = cube.home_x
        cube.y = cube.home_y
    window.update_physics(dt=0.016)
    assert 4.9 < window.timer_freakout_remaining <= 5.0
    assert window.speech_bubble.text == "TIME'S UP!"
    assert max(abs(cube.y - cube.home_y) for cube in window.cubes) >= 10.0
    window.close()
