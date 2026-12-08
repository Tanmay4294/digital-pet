# app/cubes.py
"""Cube data and shapes. Positions are in pixels (cell * grid index), as before."""
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from app.animation import PALETTE

PET_W, PET_H = 9, 8  # every shape is exactly 9 columns x 8 rows
LEGEND = {'#': 'body', 'L': 'belly', 'E': 'eye', 'C': 'lid', 'G': 'gold'}

SHAPE = [
    '.#.....#.',
    '.##...##.',
    '.#######.',
    '#########',
    '##E###E##',
    '###LLL###',
    '.##LLL##.',
    '.##...##.',
]

# Sleeping loaf: same 8 rows, so it sits on the same ground line.
SLEEP_SHAPE = ['.........'] * 4 + [
    '.#.....#.',
    '.#######.',
    '##C###C##',
    '###LLL###',
]

SHAPES = {'normal': SHAPE, 'sleep': SLEEP_SHAPE}

# Extra cubes for higher levels: (column, row, kind). Negative row = above the head.
LEVEL_EXTRAS = {
    1: [],
    2: [(4, -1, 'body'), (4, -2, 'body')],
    3: [(4, -1, 'body'), (4, -2, 'body'), (3, -3, 'gold'), (4, -3, 'gold'), (5, -3, 'gold')],
}


@dataclass
class Cube:
    home_x: float
    home_y: float
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    color: str = PALETTE['walk']
    # --- new fields (all have defaults, so old Cube(...) calls still work) ---
    kind: str = 'body'
    target_color: str = ''    # '' means: keep the current color
    color_delay: float = 0.0  # seconds to wait before the color starts changing
    alpha: float = 1.0
    target_alpha: float = 1.0
    delay: float = 0.0        # seconds to wait before the cube starts moving


def parse_shape(rows: Sequence[str], extras: Sequence[Tuple[int, int, str]] = ()):
    cells = [
        (x, y, LEGEND[ch])
        for y, row in enumerate(rows)
        for x, ch in enumerate(row)
        if ch in LEGEND
    ]
    cells.extend(extras)
    return cells


def make_cubes(shape: Optional[List[str]] = None, cell: int = 9,
               color: str = PALETTE['walk'], extras=()) -> List[Cube]:
    rows = shape if shape is not None else SHAPE
    return [
        Cube(
            float(x * cell),
            float(y * cell),
            float(x * cell),
            float(y * cell),
            color=color,
            kind=kind,
        )
        for x, y, kind in parse_shape(rows, extras)
    ]


def morph_to_shape(cubes: List[Cube], rows, cell: int, extras=()) -> List[Cube]:
    """Re-assign cubes to a new shape. Extra cubes fade out, missing ones fade in.
    Returns the new cube list (use it as self.cubes)."""
    targets = sorted(parse_shape(rows, extras), key=lambda t: (t[1], t[0]))
    cubes = sorted(cubes, key=lambda c: (c.home_y, c.home_x))
    while len(cubes) < len(targets):
        src = random.choice(cubes)
        clone = Cube(src.x, src.y, src.x, src.y, color=src.color, kind=src.kind)
        clone.alpha = 0.0
        cubes.append(clone)
    for i, c in enumerate(cubes):
        if i < len(targets):
            tx, ty, kind = targets[i]
            c.home_x, c.home_y, c.kind = float(tx * cell), float(ty * cell), kind
            c.target_alpha = 1.0
        else:  # surplus cube: slide into the body and fade
            tx, ty, _ = random.choice(targets)
            c.home_x, c.home_y = float(tx * cell), float(ty * cell)
            c.target_alpha = 0.0
    return cubes
