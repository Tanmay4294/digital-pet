import pytest
from PySide6.QtWidgets import QApplication

from app.behavior import WalkPlanner
from app.cubes import make_cubes
from app.animation import apply_walk_wave
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_walk_planner_alternates():
    now = {'t': 100.0}
    # Deterministic rng returns midpoint: walk 6.5s, idle 4.5s
    planner = WalkPlanner(rng=lambda a, b: (a + b) / 2.0, clock=lambda: now['t'])
    assert planner.update() is True

    now['t'] += 6.4
    assert planner.update() is True

    # Past 6.5s -> switches to idle
    now['t'] += 0.2
    assert planner.update() is False

    now['t'] += 4.4
    assert planner.update() is False

    # Past 4.5s -> switches back to walk
    now['t'] += 0.2
    assert planner.update() is True


def test_caterpillar_hop_lifts_positive_columns_only_and_reverses():
    cubes_fwd = make_cubes(cell=9)
    apply_walk_wave(cubes_fwd, phase=1.5, direction=1, cell=9, dt=0.016)
    lifted_fwd = {int(c.home_x // 9) for c in cubes_fwd if c.y < c.home_y - 0.01}
    resting_fwd = {int(c.home_x // 9) for c in cubes_fwd if abs(c.y - c.home_y) < 0.01}

    # Some columns lift while others stay resting (only positive half hops)
    assert len(lifted_fwd) > 0
    assert len(resting_fwd) > 0
    assert all(c.y <= c.home_y + 1e-6 for c in cubes_fwd)

    # Reversing direction changes which columns hop
    cubes_rev = make_cubes(cell=9)
    apply_walk_wave(cubes_rev, phase=1.5, direction=-1, cell=9, dt=0.016)
    lifted_rev = {int(c.home_x // 9) for c in cubes_rev if c.y < c.home_y - 0.01}
    assert lifted_rev != lifted_fwd


def test_window_tick_uses_planner_and_keep_still(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    w.planner = WalkPlanner(rng=lambda a, b: 5.0, clock=lambda: 0.0)
    w.is_paused = False
    w.tick()
    assert w.state_context['walking'] is True

    w.set_keep_still(True)
    w.tick()
    assert w.state_context['walking'] is False

    # Turning Keep still off resumes movement immediately, even if the planner
    # had been in its standing interval.
    w.planner.walking = False
    w.planner.until = 100.0
    w.set_keep_still(False)
    assert w.planner.update() is True
    assert w.state_context['walking'] is True
    w.close()
