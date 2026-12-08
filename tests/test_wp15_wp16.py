from datetime import datetime
import pytest
from PySide6.QtWidgets import QApplication

from app.animation import DIGITS, sign_rows
from app.layout import pet_layout, prop_origin
from app.timers import greeting
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_wp15_sign_rows_digits_and_overdue():
    rows_3 = sign_rows(3)
    assert rows_3[0] == '#' * len(rows_3[0])
    assert rows_3[-1] == '#' * len(rows_3[0])
    assert rows_3[1:-1] == ['# ' + g + ' #' for g in DIGITS['3']]

    rows_0 = sign_rows(0)
    rows_neg = sign_rows(-4)
    assert rows_0 == rows_neg
    assert rows_0[1:-1] == ['#  #  #', '#  #  #', '#  #  #', '#     #', '#  #  #']

    # Fits at sizes 2..14
    for size in range(2, 15):
        layout = pet_layout(size)
        prop_cell = max(1, round(size * 0.45))
        x, y = prop_origin(layout, rows_3, prop_cell, 'above', lift_cells=1)
        assert x >= 0 and y >= 0
        assert x + len(rows_3[0]) * prop_cell <= layout.win_w


def test_wp16_startup_assembly_delay_and_time_greeting(qapp, tmp_path):
    assert greeting(8) == 'Good morning!'
    assert greeting(14) == 'Good afternoon!'
    assert greeting(19) == 'Good evening!'
    assert greeting(23) == 'Working late?'

    w = PetWindow(settings_path=tmp_path / 'settings.json')
    assert any(c.delay > 0.0 for c in w.cubes)
    assert all(0.0 <= c.delay <= 0.9 for c in w.cubes)

    w.startup_greeting_timer = 0.01
    w.startup_greeting_shown = False
    w.update_physics(0.02)
    assert w.speech_bubble is not None
    now_dt = datetime.now()
    assert greeting(now_dt.hour) in w.speech_bubble.text
    assert now_dt.strftime('%a %d %b') in w.speech_bubble.text
    w.close()
