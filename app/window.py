import math
import time
from typing import Optional, List

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtGui import QPainter, QColor

from app.cubes import make_cubes, Cube
from app.animation import (
    PALETTE,
    spring,
    apply_squash,
    apply_jump,
    set_cubes_color,
)

# Mini 5x5 pixel heart shape for click reaction
HEART_SHAPE = [
    " # # ",
    "#####",
    "#####",
    " ### ",
    "  #  ",
]

class HeartParticle:
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y
        self.opacity = 1.0
        self.lifetime = 0.8  # seconds
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.y -= 25.0 * dt  # float upward
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

class PetWindow(QWidget):
    def __init__(self, cubes: Optional[List[Cube]] = None):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(180, 160)

        # Position above taskbar
        primary_screen = QApplication.primaryScreen()
        if primary_screen:
            area = primary_screen.availableGeometry()
            self.move(area.left() + 60, area.bottom() - self.height() + 1)

        # Data-driven cube particles
        self.cubes = cubes if cubes is not None else make_cubes()

        # Walk parameters
        self.direction = 1       # +1 for right, -1 for left
        self.speed = 48.0        # pixels per second
        self.walk_phase = 0.0
        self.is_walking = True

        # Drag & Click state
        self.drag_origin: Optional[QPoint] = None
        self.drag_start_global: Optional[QPoint] = None
        self.is_dragging = False
        self.drag_threshold = 6  # pixels to distinguish click vs drag
        self.last_mouse_pos: Optional[QPoint] = None

        # Click & Heart reaction
        self.click_cooldown = 0.0
        self.heart: Optional[HeartParticle] = None

        # Time delta management
        self.last_tick_time = time.monotonic()

        # Render & physics loop (~60 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def advance_walk(self, dt: float):
        screen = self.screen()
        if not screen:
            return
        area = screen.availableGeometry()

        next_x = self.x() + round(self.direction * self.speed * dt)
        if next_x < area.left() or next_x + self.width() > area.right():
            self.direction *= -1
            # Clamp inside boundaries
            clamped_x = max(area.left(), min(next_x, area.right() - self.width()))
            self.move(clamped_x, self.y())
        else:
            self.move(next_x, self.y())

        # Phase-offset wave for walking animation
        self.walk_phase += dt * 9.0
        for index, c in enumerate(self.cubes):
            target_y = c.home_y + 3.0 * math.sin(self.walk_phase - index * 0.25)
            spring(c, c.home_x, target_y, dt)

    def update_physics(self, dt: float):
        # Update click cooldown and reset color if needed
        if self.click_cooldown > 0:
            self.click_cooldown = max(0.0, self.click_cooldown - dt)
            if self.click_cooldown == 0.0 and not self.is_dragging:
                set_cubes_color(self.cubes, PALETTE['walk'])

        # Update heart particle
        if self.heart:
            if not self.heart.update(dt):
                self.heart = None

        # If dragging, spring towards home coordinates with slight trailing inertia
        if self.is_dragging:
            for c in self.cubes:
                spring(c, c.home_x, c.home_y, dt, k=90.0, damping=12.0)
        elif self.is_walking:
            self.advance_walk(dt)
        else:
            # Idle spring settling
            for c in self.cubes:
                spring(c, c.home_x, c.home_y, dt)

    def tick(self):
        now = time.monotonic()
        dt = min(max(now - self.last_tick_time, 0.001), 0.04)
        self.last_tick_time = now

        self.update_physics(dt)
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_origin = e.globalPosition().toPoint() - self.pos()
            self.drag_start_global = e.globalPosition().toPoint()
            self.last_mouse_pos = e.globalPosition().toPoint()
            self.is_dragging = False

    def mouseMoveEvent(self, e):
        if self.drag_origin is not None:
            current_pos = e.globalPosition().toPoint()
            if not self.is_dragging and self.drag_start_global is not None:
                distance = (current_pos - self.drag_start_global).manhattanLength()
                if distance >= self.drag_threshold:
                    self.is_dragging = True
                    set_cubes_color(self.cubes, PALETTE['drag'])

            if self.is_dragging:
                # Calculate mouse delta for inertia trailing effect on cubes (clamped)
                if self.last_mouse_pos is not None:
                    dx = max(-20.0, min(float(current_pos.x() - self.last_mouse_pos.x()), 20.0))
                    dy = max(-20.0, min(float(current_pos.y() - self.last_mouse_pos.y()), 20.0))
                    for c in self.cubes:
                        c.vx -= dx * 2.0
                        c.vy -= dy * 2.0
                self.last_mouse_pos = current_pos
                self.move(current_pos - self.drag_origin)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self.is_dragging:
                # Drag end: trigger landing squash bounce
                self.is_dragging = False
                set_cubes_color(self.cubes, PALETTE['walk'])
                for c in self.cubes:
                    c.vx = 0.0
                    c.vy = 80.0  # Landing squash impulse downwards, springing back
            elif self.drag_origin is not None:
                # Click event: jump + pink heart reaction
                self.on_pet_clicked()

            self.drag_origin = None
            self.drag_start_global = None
            self.last_mouse_pos = None

    def on_pet_clicked(self):
        """React to user click: pink color, jump spring, and floating heart."""
        self.click_cooldown = 0.5
        set_cubes_color(self.cubes, PALETTE['click'])
        apply_jump(self.cubes, impulse_y=-100.0)

        # Spawn heart above creature center
        self.heart = HeartParticle(x=80.0, y=10.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw floating heart prop if active
        if self.heart and self.heart.opacity > 0:
            heart_color = QColor(PALETTE['click'])
            heart_color.setAlphaF(self.heart.opacity)
            cell_size = 4
            for hy, hrow in enumerate(HEART_SHAPE):
                for hx, hch in enumerate(hrow):
                    if hch == '#':
                        px = int(self.heart.x + hx * cell_size)
                        py = int(self.heart.y + hy * cell_size)
                        painter.fillRect(px, py, cell_size, cell_size, heart_color)

        # Draw each particle cube
        cube_size = 8
        offset_x = 20
        offset_y = 20
        for cube in self.cubes:
            color = QColor(cube.color)
            painter.fillRect(
                int(cube.x) + offset_x,
                int(cube.y) + offset_y,
                cube_size,
                cube_size,
                color
            )
