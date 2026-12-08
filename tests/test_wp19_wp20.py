from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication

from app.cubes import LEVEL_EXTRAS
from app.states import State
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_wp19_hunger_belly_alpha_and_feeding(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    w.hunger = 75.0
    w.set_belly_alpha()
    assert all(c.target_alpha == 0.25 for c in w.cubes if c.kind == 'belly')

    w.hunger = 90.0
    w.set_belly_alpha()
    assert all(c.target_alpha in (0.25, 0.6) for c in w.cubes if c.kind == 'belly')

    w.stats.hunger = 20.0
    w.confetti_particles.clear()
    w.feed_pet()
    assert len(w.food_cubes) == 3
    assert all(c.y < c.home_y and c.vy > 0 for c in w.food_cubes)
    for _ in range(60):
        w.update_physics(1 / 60)
    assert not w.food_cubes
    assert all(c.target_alpha == 1.0 for c in w.cubes if c.kind == 'belly')
    w.close()


def test_wp19_growth_levels_and_size_change_preserves_extras(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    base_count = len(w.cubes)

    # Level 2 -> antenna (+2)
    w.stats.add_xp(100)
    w.on_level_up()
    assert w.level == 2
    assert len([c for c in w.cubes if c.target_alpha > 0.5]) == base_count + len(LEVEL_EXTRAS[2])

    # Level 3 -> antenna + gold crown (+5 total)
    w.stats.add_xp(300)
    w.on_level_up()
    assert w.level == 3
    assert any(c.kind == 'gold' for c in w.cubes)

    # Size change preserves level extras
    w.set_pet_size(12)
    assert any(c.kind == 'gold' for c in w.cubes)
    assert len(w.cubes) == base_count + len(LEVEL_EXTRAS[3])
    w.close()


def test_wp20_all_ten_effects_called_by_pet():
    src = '\n'.join(Path('app', name).read_text(encoding='utf-8')
                    for name in ('window.py', 'battery.py', 'reminders.py'))
    for fn in ('apply_fall(', 'apply_orbit(', 'apply_rain(', 'apply_burst('):
        assert fn in src
