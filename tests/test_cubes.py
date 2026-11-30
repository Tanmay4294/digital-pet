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
    expected_count = sum(row.count('#') for row in SHAPE)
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
