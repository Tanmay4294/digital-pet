import pytest
from app.cubes import Cube, SHAPE, make_cubes

def test_cube_dataclass_defaults():
    c = Cube(home_x=10.0, home_y=20.0, x=10.0, y=20.0)
    assert c.home_x == 10.0
    assert c.home_y == 20.0
    assert c.x == 10.0
    assert c.y == 20.0
    assert c.vx == 0.0
    assert c.vy == 0.0
    assert c.color == '#20d6c7'

def test_make_cubes_default_shape():
    cubes = make_cubes()
    # Count '#' in SHAPE
    expected_count = sum(ch != '.' for row in SHAPE for ch in row)
    assert len(cubes) == expected_count
    assert len(cubes) > 0

    # Ensure positions match cell multiple
    cell = 9
    for c in cubes:
        assert c.home_x == c.x
        assert c.home_y == c.y
        assert c.home_x % cell == 0
        assert c.home_y % cell == 0

def test_make_cubes_custom_shape():
    custom_shape = [
        "##",
        "##"
    ]
    cubes = make_cubes(shape=custom_shape, cell=10, color='#ff0000')
    assert len(cubes) == 4
    for c in cubes:
        assert c.color == '#ff0000'
        assert c.x in [0.0, 10.0]
        assert c.y in [0.0, 10.0]

@pytest.mark.parametrize("size", range(2, 15))
def test_eye_symmetry_and_layout(size):
    from app.layout import pet_layout
    assert len(SHAPE) == 8 and all(len(row) == 9 and row == row[::-1] for row in SHAPE)
    eyes = sorted((c.home_x, c.home_y) for c in make_cubes(cell=size) if c.kind == 'eye')
    assert eyes == [(2 * size, 4 * size), (6 * size, 4 * size)]
    layout = pet_layout(size)
    for x, y in eyes:
        assert layout.off_x + x + layout.cube <= layout.win_w
        assert layout.off_y + y + layout.cube <= layout.win_h
