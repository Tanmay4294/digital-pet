from math import exp, sin
from typing import List, Optional

# Phase 7 Palette centralized reference
PALETTE = {
    'idle': '#20d6c7',
    'walk': '#20d6c7',
    'drag': '#8ff9e9',
    'sleep': '#f5fbff',
    'click': '#ff8acb',
    'cpu_warm': '#ffb347',
    'cpu_panic': '#ff304f',
    'ram': '#f28a34',
    'low_battery': '#ef3340',
    'charging': '#39e879',
    'offline': '#728ca6',
    'download': '#16e0ff',
    'usb': '#ae76ff',
    'break': '#f3a05d',
    'water': '#369cf5',
    'eyes': '#f5f5ff',
    'focus': '#2558b9',
    'night': '#5864a8',
    'deadline': '#ff7043',
    'level_up': '#ffd05a'
}

def spring(cube, target_x: float, target_y: float, dt: float, k: float = 75.0, damping: float = 14.0):
    """
    Update a cube particle's position towards (target_x, target_y) using damped spring physics.
    Clamps dt to 0.04 to prevent instability on frame drops.
    """
    dt = min(dt, 0.04)
    cube.vx += (target_x - cube.x) * k * dt
    cube.vy += (target_y - cube.y) * k * dt
    decay = exp(-damping * dt)
    cube.vx *= decay
    cube.vy *= decay
    cube.x += cube.vx * dt
    cube.y += cube.vy * dt

# Mini 4x4 pixel Z shape for sleep Zzz particles
Z_SHAPE = [
    "####",
    "  # ",
    " #  ",
    "####",
]

class ZParticle:
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y
        self.opacity = 1.0
        self.lifetime = 1.6  # seconds
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.y -= 18.0 * dt  # float slowly upward
        self.x += 10.0 * dt  # drift right
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

def apply_squash(cubes: List, impulse_y: float = 60.0):
    """
    Applies vertical squash/bounce impulse to all cubes, which springs back to home positions.
    """
    for c in cubes:
        c.vy += impulse_y

def apply_jump(cubes: List, impulse_y: float = -90.0):
    """
    Applies upward jump impulse to all cubes.
    """
    for c in cubes:
        c.vy += impulse_y

def apply_scatter(cubes: List, intensity: float = 6.0):
    """
    Applies random scatter displacement/velocity for CPU panic at 100%.
    """
    import random
    for c in cubes:
        c.vx += (random.random() * 2 - 1) * intensity * 20.0
        c.vy += (random.random() * 2 - 1) * intensity * 20.0

def set_cubes_color(cubes: List, color: str):
    """
    Sets the color of all cubes.
    """
    for c in cubes:
        c.color = color
