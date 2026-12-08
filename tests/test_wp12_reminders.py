from unittest.mock import patch
import pytest
from PySide6.QtWidgets import QApplication

from app.behavior import ActiveReminders
from app.window import PetWindow
from app.reminders import REMINDER_SECONDS, REMINDER_TEXT


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_active_reminders_pc_time_and_reset():
    ar = ActiveReminders()

    # Away (idle >= 60) or suppressed -> nothing counts
    assert ar.tick(3600.0, idle_seconds=60.0, suppressed=False) == []
    assert ar.tick(3600.0, idle_seconds=0.0, suppressed=True) == []
    assert ar.used['break'] == 0.0

    # Active 1800s -> eyes fires
    assert ar.tick(1800.0, idle_seconds=5.0, suppressed=False) == ['eyes']

    # Active another 900s (total 2700s) -> water fires
    assert ar.tick(900.0, idle_seconds=5.0, suppressed=False) == ['water']

    # Away 5+ min (300s) resets break clock
    assert ar.tick(10.0, idle_seconds=300.0, suppressed=False) == []
    assert ar.used['break'] == 0.0

    # Active 7200s -> break fires; water fires 2x in 2h
    ar2 = ActiveReminders()
    water_count = 0
    break_count = 0
    for _ in range(8):
        due = ar2.tick(900.0, idle_seconds=0.0, suppressed=False)
        water_count += due.count('water')
        break_count += due.count('break')
    assert water_count == 2
    assert break_count == 1


def test_window_reminders_durations_and_speech(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    for kind in ('break', 'water', 'eyes'):
        w.state_context['reminder'] = None
        w.speech_bubble = None
        w.active_reminders = ActiveReminders({'break': 10.0, 'water': 10.0, 'eyes': 10.0})
        w.active_reminders.used = {k: (10.0 if k == kind else 0.0) for k in ('break', 'water', 'eyes')}
        with patch('app.window.system_snapshot', return_value={'cpu': 10.0, 'ram': 30.0, 'battery': None, 'plugged': False}):
            w.sample_telemetry()
        assert w.state_context['reminder'] == kind
        assert w.reminder_timer == REMINDER_SECONDS[kind]
        assert w.speech_bubble is not None
        assert w.speech_bubble.text == REMINDER_TEXT[kind]
    w.close()
