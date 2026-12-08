import math
from math import cos, exp, pi, sin
import random
from typing import List, Optional

from app.colors import hex_to_rgb, kind_colors, lerp_hex, rgb_to_hex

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
    'battery_critical_visual': '#ff273c',
    'battery_shed_visual': '#ed3447',
    'charging': '#39e879',
    'charging_visual': '#35df70',
    'offline': '#728ca6',
    'download': '#16e0ff',
    'usb': '#ae76ff',
    'break': '#f3a05d',
    'water': '#369cf5',
    'eyes': '#f5f5ff',
    'focus': '#2558b9',
    'night': '#5864a8',
    'deadline': '#ff7043',
    'level_up': '#ffd05a',
    'morning': '#56e6b4',
    'evening': '#a46cdd',
    'night_deep': '#3d6b9c',
    'deadline_urgent': '#ff7043',
    'deadline_upcoming': '#ffa726',
    'offline_question': '#ffffff',
    'typing': '#16e0ff',
    'bored': '#858b92',
    'sparkle': '#fff2a6',
    'gray': '#7f8c9a',
    'flash_red_dark': '#7a0c18',
    'full_gold_light': '#ffe999',
    'rainbow_purple': '#a46cdd',
    'particle_star': '#a8b5ff',
    'particle_shed': '#ed3447',
    'particle_charge': '#35df70',
    'focus_break': '#39e879',
    'app_laptop': '#369cf5',
    'app_globe': '#16e0ff',
    'app_headphones': '#ae76ff',
    'tray_background': '#17252d',
    'tray_foreground': '#20d6c7',
    'coin': '#ffd05a',
    'butterfly': '#ae76ff',
    'focus_break_color': '#39e879',
    'white': '#ffffff'
}

EFFECTS = ('wave', 'scatter', 'fall', 'assemble', 'dissolve', 'ripple', 'orbit', 'rain', 'burst', 'morph')
PROPS = ('heart', 'zzz', 'laptop', 'headphones', 'globe', 'moon', 'battery', 'lightning', 'usb', 'parcel', 'water_drop', 'eye', 'deadline_sign', 'coin', 'butterfly')

def spring(cube, target_x: float, target_y: float, dt: float, k: float = 75.0, damping: float = 14.0):
    """REPLACEMENT for the old spring(): identical physics, plus a start delay."""
    dt = min(dt, 0.04)
    delay = getattr(cube, 'delay', 0.0)
    if delay > 0:  # staggered effects: wait, then move
        cube.delay = max(0.0, delay - dt)
        return
    cube.vx += (target_x - cube.x) * k * dt
    cube.vy += (target_y - cube.y) * k * dt
    decay = math.exp(-damping * dt)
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

# Pixel Wi-Fi symbol for offline/reconnect (5 rows x 7 cols, 1 row per arc)
WIFI_SHAPE = [
    ".#####.",
    "#.....#",
    "..###..",
    ".#...#.",
    "...#...",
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
    def __init__(self, x: float, y: float, color: str = PALETTE['particle_star']):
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


class SpeechBubble:
    """Pixel-bordered speech bubble with nonblocking typewriter progression."""
    def __init__(self, text: str, lifetime: float = 4.0, chars_per_second: float = 24.0):
        self.text = str(text)[:120]
        self.lifetime = max(0.5, float(lifetime))
        self.chars_per_second = max(1.0, float(chars_per_second))
        self.age = 0.0

    @property
    def visible_text(self) -> str:
        if not self.text:
            return ''
        count = min(len(self.text), max(1, int(self.age * self.chars_per_second)))
        return self.text[:count]

    def update(self, dt: float) -> bool:
        self.age += max(0.0, dt)
        return self.age < self.lifetime


def apply_idle_face(cubes: List, phase: float, look_direction: int, dt: float = 0.016):
    """Reusable gentle idle bob with a small directional face lean."""
    bob = 2.0 * sin(phase)
    for cube in cubes:
        lean = max(-1, min(1, int(look_direction))) * (1.2 if 25 <= cube.home_y <= 45 else 0.0)
        spring(cube, cube.home_x + lean, cube.home_y + bob, dt)

class ShedParticle:
    """Falling red cube particle for low-battery shedding (<20%)."""
    def __init__(self, x: float, y: float, color: str = PALETTE['particle_shed']):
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
    def __init__(self, x: float, y: float, color: str = PALETTE['particle_charge']):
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
    def __init__(self, x: float, y: float, color: str = PALETTE['download']):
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

def apply_fall(cubes: List, intensity: float = 8.0):
    """Drop cubes downward with a small deterministic horizontal sway."""
    for index, cube in enumerate(cubes):
        cube.vy += intensity * (1.0 + (index % 4) * 0.12)
        cube.vx += sin(index * 0.7) * intensity * 0.18

def apply_orbit(cubes: List, phase: float, radius: float = 8.0, dt: float = 0.016):
    """Spring cubes around their home points on a phase-offset orbit."""
    for index, cube in enumerate(cubes):
        angle = phase + 2.0 * pi * index / max(1, len(cubes))
        spring(cube, cube.home_x + cos(angle) * radius, cube.home_y + sin(angle) * radius, dt)

def apply_rain(cubes: List, intensity: float = 8.0):
    """Apply downward rain velocity with bounded horizontal drift."""
    for index, cube in enumerate(cubes):
        cube.vy += intensity * (1.0 + (index % 3) * 0.15)
        cube.vx += sin(index) * intensity * 0.12

def apply_burst(cubes: List, intensity: float = 8.0):
    """Burst cubes radially away from the grid center."""
    if not cubes:
        return
    cx = sum(c.home_x for c in cubes) / len(cubes)
    cy = sum(c.home_y for c in cubes) / len(cubes)
    for cube in cubes:
        dx, dy = cube.home_x - cx, cube.home_y - cy
        length = max(1.0, (dx * dx + dy * dy) ** 0.5)
        cube.vx += dx / length * intensity * 5.0
        cube.vy += dy / length * intensity * 5.0

def apply_wave(cubes: List, amplitude: float = 12.0):
    """
    Applies a sequential vertical wave velocity across the cubes.
    """
    for i, c in enumerate(cubes):
        c.vy -= amplitude * (1.0 + 0.3 * sin(i * 0.5)) * 5.0

RAINBOW_PALETTE = [PALETTE['cpu_panic'], PALETTE['ram'], PALETTE['level_up'], PALETTE['charging'], PALETTE['download'], PALETTE['rainbow_purple']]


def apply_ripple(cubes: List, phase: float, speed: float = 1.0, dt: float = 0.016):
    """
    Applies a light-blue key-rate ripple wave across cubes reacting to typing speed.
    """
    amp = min(8.0, 1.0 + max(0.0, speed) * 1.2)
    for idx, c in enumerate(cubes):
        target_y = c.home_y + amp * sin(phase - idx * 0.4)
        spring(c, c.home_x, target_y, dt)


def apply_equalizer_dance(cubes: List, phase: float, intensity: float = 0.0, dt: float = 0.016, beat: float = 0.0, dance_phase: Optional[float] = None, bpm: float = 0.0):
    """
    Stretch and bounce each cube column like a rainbow audio visualizer.
    """
    strength = max(0.0, min(1.0, float(intensity)))
    beat_strength = max(0.0, min(1.0, float(beat)))
    visualizer_beat = max(beat_strength ** 1.2, strength * 0.35)
    set_equalizer_colors(cubes)
    columns = {}
    for cube in cubes:
        columns.setdefault(int(cube.home_x // 9), []).append(cube)

    for col, column_cubes in columns.items():
        top = min(cube.home_y for cube in column_cubes)
        bottom = max(cube.home_y for cube in column_cubes)
        center = (top + bottom) * 0.5
        activity = 0.12 + 0.88 * abs(sin(phase * 1.15 + col * 1.25))
        stretch = 1.0 + (0.015 + 0.42 * visualizer_beat) * activity
        bounce = sin(phase * 0.75 + col * 1.7) * (0.2 + 6.5 * visualizer_beat) * activity
        for index, cube in enumerate(column_cubes):
            # Transient loopback energy drives a visible, fast shake; quieter
            # passages keep the same gentle column motion at lower amplitude.
            bpm_shake = 0.0
            if bpm >= 120.0:
                bpm_shake = 0.65 + 0.35 * min(1.0, (bpm - 120.0) / 60.0)
            shake_phase = phase * (4.2 + bpm_shake * 3.0) + index * 2.4 + col * 0.9
            cube_shake = max(max(0.0, (beat_strength - 0.55) / 0.45) ** 1.5, bpm_shake)
            shake = sin(shake_phase) * cube_shake * 16.0
            # Trace an upper semicircle in each direction: land at each side,
            # then lift through the middle as the pet travels across. Scale
            # both axes together so quiet beats stay calm and strong beats
            # produce a broader, higher jump.
            sway_phase = phase * 0.65 if dance_phase is None else dance_phase
            dance_scale = 1.45 * beat_strength ** 1.5
            dance_span = (12.0 + 2.0 * strength) * dance_scale
            side_bounce = cos(sway_phase) * dance_span
            dance_jump = -abs(sin(sway_phase)) * dance_span
            target_y = center + (cube.home_y - center) * stretch + bounce + shake + dance_jump
            target_x = cube.home_x + side_bounce + sin(shake_phase * 0.83) * cube_shake * 6.0
            spring(cube, target_x, target_y, dt, k=240.0, damping=14.0)


def set_equalizer_colors(cubes: List):
    """Set each cube to its rainbow column color without changing its position."""
    for c in cubes:
        col = int(c.home_x // 9) % len(RAINBOW_PALETTE)
        c.color = RAINBOW_PALETTE[col]


def apply_effect(name: str, cubes: List, *, phase: float = 0.0, intensity: float = 8.0, speed: float = 1.0, dt: float = 0.016):
    """Apply one of the ten reusable cube-grid effects by name."""
    effects = {
        'wave': lambda: apply_wave(cubes, amplitude=intensity),
        'scatter': lambda: apply_scatter(cubes, intensity=intensity),
        'fall': lambda: apply_fall(cubes, intensity=intensity),
        'assemble': lambda: apply_assemble(cubes, spread=intensity),
        'dissolve': lambda: apply_dissolve(cubes, intensity=intensity),
        'ripple': lambda: apply_ripple(cubes, phase, speed=speed, dt=dt),
        'orbit': lambda: apply_orbit(cubes, phase, radius=intensity, dt=dt),
        'rain': lambda: apply_rain(cubes, intensity=intensity),
        'burst': lambda: apply_burst(cubes, intensity=intensity),
        'morph': lambda: apply_morph(cubes, intensity=intensity),
    }
    try:
        action = effects[name]
    except KeyError as exc:
        raise ValueError(f"Unknown effect {name!r}; expected one of {EFFECTS}") from exc
    action()


def effect_state(name: str, cubes: List, *, phase: float = 0.0, intensity: float = 8.0, speed: float = 1.0, dt: float = 0.016):
    """Return a reusable effect callback for composing an animation sequence."""
    if name not in EFFECTS:
        raise ValueError(f"Unknown effect {name!r}; expected one of {EFFECTS}")
    return lambda: apply_effect(name, cubes, phase=phase, intensity=intensity, speed=speed, dt=dt)


def set_cubes_color(cubes: List, color: str):
    """
    Sets the color of all cubes.
    """
    for c in cubes:
        c.color = color


DIGITS = {
    '0': ['###', '# #', '# #', '# #', '###'],
    '1': [' # ', '## ', ' # ', ' # ', '###'],
    '2': ['###', '  #', '###', '#  ', '###'],
    '3': ['###', '  #', '###', '  #', '###'],
    '4': ['# #', '# #', '###', '  #', '  #'],
    '5': ['###', '#  ', '###', '  #', '###'],
    '6': ['###', '#  ', '###', '# #', '###'],
    '7': ['###', '  #', '  #', '  #', '  #'],
    '8': ['###', '# #', '###', '# #', '###'],
    '9': ['###', '# #', '###', '  #', '###'],
}


def sign_rows(days_left):
    """Deadline sign: a frame with the days-left number inside ('!' sign if overdue)."""
    text = '!' if days_left <= 0 else str(min(days_left, 99))
    glyphs = [DIGITS[ch] if ch in DIGITS else [' # ', ' # ', ' # ', '   ', ' # '] for ch in text]
    inner = []
    for r in range(5):
        inner.append(' '.join(g[r].ljust(3)[:3] for g in glyphs))
    width = len(inner[0]) + 4
    rows = ['#' * width]
    for line in inner:
        rows.append('# ' + line + ' #')
    rows.append('#' * width)
    return rows


def set_target_color(cubes, base_hex, stagger=None, cell=9, rows=8):
    """Choose a new color. Cubes fade to it; they never snap.
    stagger='bottom_up' fills like a battery; 'from_eyes' floods outward from the face."""
    palette = kind_colors(base_hex)
    for c in cubes:
        c.target_color = palette.get(getattr(c, 'kind', 'body'), palette['body'])
        col, row = c.home_x / cell, c.home_y / cell
        if stagger == 'bottom_up':
            c.color_delay = max(0.0, (rows - 1 - row)) * 0.09
        elif stagger == 'from_eyes':
            c.color_delay = math.hypot(col - 4, row - 4) * 0.07
        else:
            c.color_delay = 0.0


def ease_colors(cubes, dt, rate=6.0):
    """Call once per frame. Each channel moves at least 1 step, so it always arrives."""
    k = min(1.0, rate * dt)
    for c in cubes:
        if c.color_delay > 0:
            c.color_delay = max(0.0, c.color_delay - dt)
        elif c.target_color and c.color != c.target_color:
            out = []
            for a, b in zip(hex_to_rgb(c.color), hex_to_rgb(c.target_color)):
                d = b - a
                step = d * k
                if d and abs(step) < 1.0:
                    step = 1.0 if d > 0 else -1.0
                out.append(b if abs(step) >= abs(d) else a + step)
            c.color = rgb_to_hex(out)


def ease_alpha(cubes, dt, rate=6.0):
    k = min(1.0, rate * dt)
    for c in cubes:
        c.alpha += (c.target_alpha - c.alpha) * k


class ColorController:
    """Call update(desired_hex) every frame. It only retargets when the color changes."""

    def __init__(self):
        self.current = None

    def update(self, cubes, desired_hex, stagger=None, cell=9, rows=8):
        if desired_hex != self.current:
            self.current = desired_hex
            set_target_color(cubes, desired_hex, stagger, cell, rows)


def apply_walk_wave(cubes, phase, direction, cell, amplitude=0.45, dt=0.016):
    """Caterpillar hop: each COLUMN hops in turn, front to back. Flips with direction."""
    for c in cubes:
        column = c.home_x / cell
        s = math.sin(phase - column * 0.7 * direction)
        lift = max(0.0, s) * amplitude * cell  # only the positive half hops
        spring(c, c.home_x, c.home_y - lift, dt)


def drop_cubes(cubes, fraction):
    """Low battery: some cubes fall off one by one and fade out."""
    for c in cubes:
        if c.kind in ('body', 'belly') and random.random() < fraction:
            c.home_y += 70
            c.target_alpha = 0.0
            c.delay = random.uniform(0.0, 0.8)


def ring_positions(count, phase, cx, cy, rx, ry):
    """Orbit positions for the Pomodoro ring (one cube per slot)."""
    return [
        (cx + math.cos(phase + 2 * math.pi * i / max(count, 1)) * rx,
         cy + math.sin(phase + 2 * math.pi * i / max(count, 1)) * ry)
        for i in range(count)
    ]


def ring_count(fraction_left, slots=10):
    return max(1, math.ceil(slots * max(0.0, min(1.0, fraction_left)))) if fraction_left > 0 else 0


def ripple_offset(column, age, strength=1.0, mid=4.0, cell=9):
    """Vertical lift (px) for one column of a ripple that started `age` seconds ago.
    Start one ripple per KEY PRESS; it travels outward from the middle of the body."""
    if age < 0 or age >= 1.0:
        return 0.0
    front = age * 9.0
    amp = max(0.0, 1.0 - abs(abs(column - mid) - front) / 1.6)
    return -amp * (1.0 - age) * strength * 0.9 * cell


def cpu_jitter_amplitude(cpu, cell):
    """Shake strength in pixels: none below 70 %, ramps up to 0.22 cell at 100 %."""
    if cpu < 70.0:
        return 0.0
    return min(1.0, (cpu - 70.0) / 30.0) * 0.22 * cell


def apply_shake(cubes, amplitude, dt=0.016):
    """Per-frame random shake around home. Use instead of plain spring() while panicking."""
    for c in cubes:
        spring(
            c,
            c.home_x + random.uniform(-amplitude, amplitude),
            c.home_y + random.uniform(-amplitude, amplitude),
            dt,
        )
