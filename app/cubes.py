from dataclasses import dataclass
from typing import List, Optional
from app.animation import PALETTE

@dataclass
class Cube:
    home_x: float
    home_y: float
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    color: str = PALETTE['walk']
    alpha: float = 1.0
    target_alpha: float = 1.0

SHAPE = [
    '  ##   ##  ',
    ' #### #### ',
    ' ########## ',
    '  ## ## ##  ',
    ' ########## ',
    '  ########  ',
    '   ######   ',
]

def make_cubes(shape: Optional[List[str]] = None, cell: int = 9, color: str = PALETTE['walk']) -> List[Cube]:
    active_shape = shape if shape is not None else SHAPE
    cubes = []
    for y, row in enumerate(active_shape):
        for x, ch in enumerate(row):
            if ch == '#':
                px = float(x * cell)
                py = float(y * cell)
                cubes.append(Cube(home_x=px, home_y=py, x=px, y=py, color=color))
    return cubes
