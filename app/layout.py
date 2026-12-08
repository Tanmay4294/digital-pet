# app/layout.py
"""One place that converts the pet's grid into window geometry. No Qt imports."""
from dataclasses import dataclass

SIDE_CELLS = 9    # empty cells left/right of the pet (room for props)
TOP_CELLS = 12    # empty cells above the pet (props, antenna, crown, bubble)
BOTTOM_CELLS = 1  # empty cells under the feet


@dataclass(frozen=True)
class PetLayout:
    cell: int
    cube: int
    win_w: int
    win_h: int
    off_x: int
    off_y: int
    feet_bottom: int  # y of the lowest pixel of the feet inside the window

    def px(self, col, row):
        """Grid cell -> window pixel. Use this for EVERY prop, eye and sparkle position."""
        return self.off_x + col * self.cell, self.off_y + row * self.cell


def pet_layout(cell, cols=9, rows=8):
    cube = max(2, cell - 1)
    off_x, off_y = SIDE_CELLS * cell, TOP_CELLS * cell
    return PetLayout(
        cell=cell,
        cube=cube,
        win_w=(cols + 2 * SIDE_CELLS) * cell,
        win_h=off_y + rows * cell + BOTTOM_CELLS * cell,
        off_x=off_x,
        off_y=off_y,
        feet_bottom=off_y + (rows - 1) * cell + cube,
    )


def ground_window_y(area_bottom, layout):
    """Window top-left y so the feet touch the taskbar edge exactly."""
    return area_bottom - layout.feet_bottom


class Gravity:
    """Drop after a drag: fall, land, report the landing so a squash can play."""

    def __init__(self, y, ground, g=2400.0):
        self.y, self.ground, self.vy, self.g, self.done = float(y), float(ground), 0.0, g, False

    def step(self, dt):
        if self.done:
            return self.y, False
        self.vy += self.g * dt
        self.y += self.vy * dt
        if self.y >= self.ground:
            self.y, self.done = self.ground, True
            return self.y, True  # True = just landed
        return self.y, False


def prop_origin(layout, rows, prop_cell, anchor='above', lift_cells=1.0):
    """Top-left pixel of a prop (laptop, box, moon...) so it scales with the pet.
    anchor: 'above' the head, 'left' or 'right' of the body. Pass lift_cells=4 at level 2+
    so props clear the antenna and crown."""
    w = max(len(r) for r in rows) * prop_cell
    h = len(rows) * prop_cell
    pet_w, pet_h = 9 * layout.cell, 8 * layout.cell
    if anchor == 'above':
        return layout.off_x + (pet_w - w) / 2, layout.off_y - h - lift_cells * layout.cell
    y = layout.off_y + pet_h - h
    if anchor == 'left':
        return layout.off_x - w - layout.cell, y
    return layout.off_x + pet_w + layout.cell, y
