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

# Pixel lightning bolt for charging state
LIGHTNING_SHAPE = [
    "  ##",
    " ## ",
    "####",
    " ## ",
    "#   ",
]

# Pixel question mark for offline state
QUESTION_SHAPE = [
    " ### ",
    "#   #",
    "  ## ",
    "  #  ",
    "     ",
    "  #  ",
]

# Pixel parcel for download complete
PARCEL_SHAPE = [
    "#####",
    "# # #",
    "#####",
    "#####",
]

# Pixel USB connector for USB plug/unplug
USB_SHAPE = [
    " ### ",
    " # # ",
    "#####",
    " ### ",
    "  #  ",
]

# Pixel water drop for water reminder
WATER_SHAPE = [
    "  #  ",
    " ### ",
    "#####",
    "#####",
    " ### ",
]

# Pixel eye for eye-rest reminder
EYE_SHAPE = [
    " ### ",
    "# # #",
    " ### ",
]

# Pixel crescent moon for late-night indigo mode
MOON_SHAPE = [
    "  ###",
    " ##  ",
    "##   ",
    " ##  ",
    "  ###",
]

# Pixel deadline sign for upcoming/due deadlines
DEADLINE_SHAPE = [
    "#####",
    "# # #",
    "# # #",
    "#   #",
    "#####",
]

# Pixel laptop for VS Code / coding apps
LAPTOP_SHAPE = [
    " #### ",
    " #  # ",
    " #### ",
    "######",
]

# Pixel globe for web browsers
GLOBE_SHAPE = [
    " ### ",
    "# # #",
    "#####",
    "# # #",
    " ### ",
]

# Pixel headphones for games / music
HEADPHONES_SHAPE = [
    " ### ",
    "#   #",
    "#   #",
    "## ##",
]

class FallingStarParticle:
    """Late-night falling star particle."""
    def __init__(self, x: float, y: float, color: str = '#a8b5ff'):
        self.x = x
        self.y = y
        self.color = color
        self.opacity = 1.0
        self.lifetime = 1.2
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.x -= 45.0 * dt
        self.y += 35.0 * dt
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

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

class ShedParticle:
    """Falling red cube particle for low-battery shedding (<20%)."""
    def __init__(self, x: float, y: float, color: str = '#ed3447'):
        import random
        self.x = x
        self.y = y
        self.vx = (random.random() - 0.5) * 30.0
        self.vy = -10.0 + random.random() * 20.0
        self.color = color
        self.opacity = 1.0
        self.lifetime = 1.0
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.vy += 120.0 * dt  # gravity
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

class LightningParticle:
    """Floating lightning bolt particle shown once on charging start."""
    def __init__(self, x: float, y: float, color: str = '#35df70'):
        self.x = x
        self.y = y
        self.color = color
        self.opacity = 1.0
        self.lifetime = 1.4
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.y -= 16.0 * dt
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

class ConfettiParticle:
    """Bursting confetti / splash cube particle for downloads, water, and celebrations."""
    def __init__(self, x: float, y: float, color: str = '#16e0ff'):
        import random
        self.x = x
        self.y = y
        self.vx = (random.random() - 0.5) * 90.0
        self.vy = -40.0 - random.random() * 55.0
        self.color = color
        self.opacity = 1.0
        self.lifetime = 1.1
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.vy += 130.0 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

class OverlayPropParticle:
    """Generic floating pixel-shape prop (parcel, USB connector, etc.) with fadeout."""
    def __init__(self, shape: List[str], x: float, y: float, color: str, cell_size: int = 4, lifetime: float = 2.0):
        self.shape = shape
        self.x = x
        self.y = y
        self.color = color
        self.cell_size = cell_size
        self.opacity = 1.0
        self.lifetime = lifetime
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.y -= 8.0 * dt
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

def apply_assemble(cubes: List, spread: float = 28.0):
    """
    Displaces cubes outward from their home positions so spring physics
    smoothly reassembles them back into the creature shape.
    """
    import random
    for c in cubes:
        c.x = c.home_x + (random.random() * 2 - 1) * spread
        c.y = c.home_y + (random.random() * 2 - 1) * spread
        c.vx = 0.0
        c.vy = 0.0

def apply_dissolve(cubes: List, intensity: float = 5.0):
    """
    Pushes cubes outward with velocity for a dissolving farewell effect,
    then spring physics pulls them back to home.
    """
    import random
    for c in cubes:
        c.vx += (random.random() * 2 - 1) * intensity * 35.0
        c.vy += (random.random() * 2 - 1) * intensity * 35.0

def apply_morph(cubes: List, intensity: float = 8.0):
    """Small procedural shape impulse used for level-up celebrations."""
    for index, cube in enumerate(cubes):
        sign = -1.0 if index % 2 else 1.0
        cube.vx += sign * intensity * 0.35
        cube.vy -= intensity * (0.5 + 0.5 * ((index % 3) / 2.0))

def apply_wave(cubes: List, amplitude: float = 12.0):
    """
    Applies a sequential vertical wave velocity across the cubes.
    """
    for i, c in enumerate(cubes):
        c.vy -= amplitude * (1.0 + 0.3 * sin(i * 0.5)) * 5.0

RAINBOW_PALETTE = [
    '#ff304f',
    '#f28a34',
    '#ffd05a',
    '#39e879',
    '#16e0ff',
    '#a46cdd',
]


def apply_ripple(cubes: List, phase: float, speed: float = 1.0, dt: float = 0.016):
    """
    Applies a light-blue key-rate ripple wave across cubes reacting to typing speed.
    """
    amp = min(8.0, 1.0 + max(0.0, speed) * 1.2)
    for idx, c in enumerate(cubes):
        target_y = c.home_y + amp * sin(phase - idx * 0.4)
        spring(c, c.home_x, target_y, dt)


def apply_equalizer_dance(cubes: List, phase: float, dt: float = 0.016):
    """
    Applies rainbow equalizer colors by column and a rhythmic dance bounce.
    Note: uses session-presence fallback timing unless WASAPI loopback RMS is provided.
    """
    for c in cubes:
        col = int(c.home_x // 9) % len(RAINBOW_PALETTE)
        c.color = RAINBOW_PALETTE[col]
        bounce = 4.0 * abs(sin(phase + col * 0.7))
        spring(c, c.home_x, c.home_y - bounce, dt)


def set_cubes_color(cubes: List, color: str):
    """
    Sets the color of all cubes.
    """
    for c in cubes:
        c.color = color
