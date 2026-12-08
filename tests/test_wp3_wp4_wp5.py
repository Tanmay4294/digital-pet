import pytest
from PySide6.QtWidgets import QApplication

from app.colors import lerp_hex, kind_colors
from app.cubes import SHAPE, SLEEP_SHAPE, LEVEL_EXTRAS, make_cubes, morph_to_shape
from app.layout import pet_layout, ground_window_y, Gravity, prop_origin
from app.animation import (
    PALETTE,
    spring,
    set_target_color,
    ease_colors,
    ease_alpha,
    ColorController,
)
from app.states import State
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


# --- WP4: Anatomy, colors, and cube kinds ---
def test_lerp_hex_and_kind_colors():
    assert lerp_hex('#000000', '#ffffff', 0.5) in ('#7f7f7f', '#808080')
    white_pal = kind_colors('#ffffff')
    assert white_pal['eye'] == '#1e1e1e'
    teal_pal = kind_colors('#20d6c7')
    assert teal_pal['eye'] == '#ffffff'
    assert teal_pal['body'] == '#20d6c7'


def test_shape_anatomy_9x8_symmetric_and_kinds():
    assert len(SHAPE) == 8
    for row in SHAPE:
        assert len(row) == 9
        assert row == row[::-1]

    cubes = make_cubes(cell=9)
    kinds = {c.kind for c in cubes}
    assert {'body', 'belly', 'eye'}.issubset(kinds)
    eyes = [c for c in cubes if c.kind == 'eye']
    assert len(eyes) == 2


def test_morph_to_shape_preserves_and_fades():
    cubes = make_cubes(cell=9)
    morphed = morph_to_shape(cubes, SLEEP_SHAPE, cell=9)
    visible = [c for c in morphed if c.target_alpha > 0.5]
    assert len(visible) == sum(ch != '.' for row in SLEEP_SHAPE for ch in row)
    restored = morph_to_shape(morphed, SHAPE, cell=9, extras=LEVEL_EXTRAS[2])
    visible_restored = [c for c in restored if c.target_alpha > 0.5]
    assert len(visible_restored) == sum(ch != '.' for row in SHAPE for ch in row) + len(LEVEL_EXTRAS[2])


# --- WP3: Window layout, ground contact, Gravity, prop placement ---
@pytest.mark.parametrize("size", range(2, 15))
def test_layout_all_sizes_fit_and_touch_taskbar(size):
    layout = pet_layout(size)
    cubes = make_cubes(cell=size)
    for c in cubes:
        assert layout.off_x + c.home_x + layout.cube <= layout.win_w
        assert layout.off_y + c.home_y + layout.cube <= layout.win_h

    area_bottom = 1040
    wy = ground_window_y(area_bottom, layout)
    assert wy + layout.feet_bottom == area_bottom

    prop_cell = max(1, round(size * 0.45))
    dummy_prop = ['#####', '#####', '#####', '#####', '#####']
    for anchor in ('above', 'left', 'right'):
        px, py = prop_origin(layout, dummy_prop, prop_cell, anchor=anchor, lift_cells=1.0)
        assert px >= 0
        assert py >= 0
        assert px + 5 * prop_cell <= layout.win_w
        assert py + 5 * prop_cell <= layout.win_h


def test_gravity_drop_lands_on_ground():
    grav = Gravity(y=100.0, ground=500.0)
    landed = False
    for _ in range(100):
        y, hit = grav.step(0.016)
        if hit:
            landed = True
            assert y == 500.0
            break
    assert landed
    assert grav.done


# --- WP5: Smooth color flow, staggers, and alpha easing ---
def test_color_controller_and_staggered_easing():
    cubes = make_cubes(cell=9)
    ctl = ColorController()

    # Bottom-up stagger: bottom row starts changing before top row
    ctl.update(cubes, PALETTE['charging'], stagger='bottom_up', cell=9, rows=8)
    bottom_delay = min(c.color_delay for c in cubes if c.home_y == 7 * 9)
    top_delay = min(c.color_delay for c in cubes if c.home_y == 0)
    assert bottom_delay < top_delay

    # Ease until arrival
    for _ in range(80):
        ease_colors(cubes, 0.04)

    expected = kind_colors(PALETTE['charging'])
    for c in cubes:
        assert c.color == expected[c.kind]

    # ColorController only retargets on change
    cubes[0].target_color = '#123456'
    ctl.update(cubes, PALETTE['charging'], stagger=None, cell=9, rows=8)
    assert cubes[0].target_color == '#123456'


def test_spring_delay_and_ease_alpha():
    cubes = make_cubes(cell=9)
    c = cubes[0]
    c.delay = 0.05
    c.x = 100.0
    spring(c, 0.0, 0.0, 0.04)
    assert c.x == 100.0  # waited while delay > 0
    spring(c, 0.0, 0.0, 0.04)
    spring(c, 0.0, 0.0, 0.04)
    assert c.x < 100.0  # moved once delay expired

    c.target_alpha = 0.0
    for _ in range(40):
        ease_alpha([c], 0.04)
    assert c.alpha < 0.05


def test_window_staggers_on_charging_and_wake(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    w.transition_state(State.WALK, State.CHARGING)
    assert w.next_stagger == 'bottom_up'

    w.next_stagger = None
    w.transition_state(State.SLEEP, State.WALK)
    assert w.next_stagger == 'from_eyes'
    w.close()
