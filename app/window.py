import math
import random
import time
from datetime import datetime
from typing import Optional, List

from PySide6.QtWidgets import QWidget, QApplication, QMenu
from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtGui import QPainter, QColor, QFontMetrics

from app.colors import kind_colors, lerp_hex
from app.layout import pet_layout, ground_window_y, Gravity, prop_origin
from app.behavior import WalkPlanner, ActiveReminders
from app.cubes import Cube, make_cubes, morph_to_shape, SHAPE, SLEEP_SHAPE, LEVEL_EXTRAS
from app.animation import (
    PALETTE,
    spring,
    apply_squash,
    apply_jump,
    apply_scatter,
    apply_assemble,
    apply_dissolve,
    apply_wave,
    apply_walk_wave,
    apply_shake,
    cpu_jitter_amplitude,
    drop_cubes,
    set_cubes_color,
    ColorController,
    ease_colors,
    ease_alpha,
    ZParticle,
    Z_SHAPE,
    ShedParticle,
    LightningParticle,
    ConfettiParticle,
    OverlayPropParticle,
    FallingStarParticle,
    LIGHTNING_SHAPE,
    QUESTION_SHAPE,
    WIFI_SHAPE,
    PARCEL_SHAPE,
    USB_SHAPE,
    WATER_SHAPE,
    EYE_SHAPE,
    MOON_SHAPE,
    DEADLINE_SHAPE,
    LAPTOP_SHAPE,
    GLOBE_SHAPE,
    HEADPHONES_SHAPE,
    apply_ripple,
    apply_equalizer_dance,
    apply_morph,
    apply_fall,
    apply_orbit,
    apply_rain,
    apply_burst,
    ring_positions,
    ring_count,
    sign_rows,
    SpeechBubble,
    apply_idle_face,
    set_equalizer_colors,
)
from app.states import State, resolve, default_state_context
from app.monitor import (
    idle_seconds,
    system_snapshot,
    CpuHysteresis,
    battery_visual,
    NetworkMonitor,
    UsbMonitor,
)
from app.events import EventQueue, DownloadWatcher
from app.timers import (
    Reminders,
    FocusTimer,
    deadline_status,
    time_palette,
    time_speed_factor,
    greeting,
    is_late_night,
)
from app.persistence import load_settings, save as save_settings, PATH as SETTINGS_PATH
from app.tray import make_cube_icon
from app.integrations import (
    active_process_name,
    map_app_prop,
    is_fullscreen_active,
    DEFAULT_GAME_ALLOWLIST,
    TypingMonitor,
    AudioMonitor,
    eligible_foreground_window,
)
from app.personality import PetStats, level_for_xp

# WP12 per-reminder durations and speech lines
REMINDER_SECONDS = {'break': 10.0, 'water': 6.0, 'eyes': 20.0}
REMINDER_TEXT = {
    'break': 'Take a break and stretch!',
    'water': 'Time to drink water',
    'eyes': 'Look away for 20 seconds',
}
APP_COLORS = {
    'laptop': PALETTE['app_laptop'],
    'globe': PALETTE['app_globe'],
    'headphones': PALETTE['app_headphones'],
}

# Mini 5x5 pixel heart shape for click reaction
HEART_SHAPE = [
    " # # ",
    "#####",
    "#####",
    " ### ",
    "  #  ",
]

class HeartParticle:
    def __init__(
        self, x: float, y: float, vx: float = 0.0, vy: float = -25.0,
        lifetime: float = 0.8, cell_size: int = 2,
    ):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.cell_size = cell_size
        self.opacity = 1.0
        self.lifetime = max(0.2, lifetime)
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        drag = math.exp(-0.55 * dt)
        self.vx *= drag
        self.vy *= drag
        self.opacity = max(0.0, 1.0 - (self.age / self.lifetime))
        return self.age < self.lifetime

class PetWindow(QWidget):
    def __init__(self, cubes: Optional[List[Cube]] = None, settings_path=SETTINGS_PATH):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Digital Cube Pet")
        # Load persisted settings & stats from AppData
        self.settings_path = settings_path
        self._custom_cubes = cubes is not None
        self.settings = load_settings(self.settings_path)
        self.pet_size = max(2, min(14, int(self.settings.get('pet_size', 9))))

        # Optional privacy-safe typing cadence and approximate audio session monitoring.
        self.typing_monitor = TypingMonitor(enabled=bool(self.settings.get('typing_monitoring', True)))
        self.typing_monitor.start()
        self.audio_monitor = AudioMonitor(
            interval=0.02,
            enabled=bool(self.settings.get('music_monitoring', True)),
        )
        self.audio_monitor.start()
        self.music_phase = 0.0
        self.music_dance_phase = 0.0
        self.idle_phase = 0.0
        self.blink_timer = random.uniform(2.5, 6.0)
        self.blink_remaining = 0.0
        self.look_direction = 1
        self.look_timer = random.uniform(1.5, 3.5)
        self.yawn_remaining = 0.0
        self.speech_bubble: Optional[SpeechBubble] = None
        self.last_speech_time = 0.0

        # Data-driven cube particles
        self.cubes = cubes if cubes is not None else make_cubes(cell=self.pet_size)

        # State management
        self.state_context = default_state_context()
        self.state_context['dnd'] = bool(self.settings.get('dnd', False))
        self.state = State.WALK

        # Walk parameters
        self.direction = 1       # +1 for right, -1 for left
        self.base_speed = max(16.0, min(96.0, float(self.settings.get('speed', 48.0))))
        self.speed = self.base_speed
        self.walk_phase = 0.0
        self.is_paused = bool(self.settings.get('keep_still', False))
        self.state_context['walking'] = not self.is_paused

        # Stats & options restored from persistence
        self.stats = PetStats(
            mood=self.settings.get('mood', 80.0),
            hunger=self.settings.get('hunger', 10.0),
            energy=self.settings.get('energy', 80.0),
            xp=self.settings.get('xp', 0),
        )
        self._grid_growth_level = self.stats.level
        if not self._custom_cubes:
            self.cubes = self.level_cubes()
        saved_level = max(1, int(self.settings.get('level', self.stats.level)))
        if self.stats.level < saved_level:
            self.stats.xp = max(self.stats.xp, (saved_level - 1) ** 2 * 100)
        self.coding_elapsed_seconds = max(0.0, float(self.settings.get('coding_elapsed_seconds', 0.0)))
        self.stats_save_elapsed = 0.0
        self.coding_xp_remainder = self.coding_elapsed_seconds % 60.0
        self._last_stats_tick = time.monotonic()
        self._coding_active = False
        self._level_up_timer = 0.0
        self.random_event_timer = random.uniform(90.0, 180.0)
        self.random_event: Optional[str] = None
        self.random_event_remaining = 0.0
        self.random_event_phase = 0.0
        self.random_sleep_phase = 0.0
        self.foreground_rect: Optional[tuple] = None
        self.edge_anchor_enabled = bool(self.settings.get('edge_anchor_enabled', False))
        self.anchor_target: Optional[QPoint] = None
        self.anchor_climb = False
        self.anchor_return_pos: Optional[QPoint] = None
        self.mood = self.stats.mood
        self.hunger = self.stats.hunger
        self.energy = self.stats.energy
        self.xp = self.stats.xp
        self.level = self.stats.level
        self.autostart = bool(self.settings.get('autostart', False))
        self.reminders_enabled = dict(self.settings.get('reminders', {'break': True, 'water': True, 'eyes': True}))

        # Sleep & loaf animation parameters
        self.sleep_phase = 0.0
        self.z_spawn_timer = 0.0
        self.z_particles: List[ZParticle] = []

        # System telemetry & hysteresis
        self.cpu_val = 0.0
        self.ram_val = 0.0
        self.cpu_hysteresis = CpuHysteresis(enter_threshold=90.0, enter_count=3,
                                           exit_threshold=80.0, exit_count=5)
        self.is_cpu_panic = False
        self.is_ram_burden = False

        # Power & Network state
        self.power_mode = 'normal'
        self.power_color = PALETTE['walk']
        self.last_power_mode: Optional[str] = None
        self.shed_particles: List[ShedParticle] = []
        self.lightning_particle: Optional[LightningParticle] = None
        self.flash_phase = 0.0
        self.offline_phase = 0.0

        self.network_monitor = NetworkMonitor(interval=5.0)
        self.network_monitor.start()

        # Overlay Events (Downloads & USB) + Health Reminders
        self.event_queue = EventQueue()
        self.overlay_cooldown = 0.0
        self.overlay_color: Optional[str] = None
        self.overlay_props: List[OverlayPropParticle] = []
        self.confetti_particles: List[ConfettiParticle] = []

        self.usb_monitor = UsbMonitor()
        self.usb_poll_counter = 0

        self.download_watcher = DownloadWatcher(
            on_complete=lambda p: self.event_queue.push('download', {'path': p})
        )
        self.download_watcher.start()

        self.reminders = Reminders()
        self.active_reminders = ActiveReminders()
        self._last_rem_tick = time.monotonic()
        self.reminder_timer = 0.0
        self.reminder_phase = 0.0

        # Pomodoro, Deadlines, and Time-of-day
        self.focus_timer_minutes = max(1, min(180, int(self.settings.get('focus_timer_minutes', 25))))
        self.focus_timer = FocusTimer(focus_minutes=self.focus_timer_minutes)
        self.timer_freakout_remaining = 0.0
        self.timer_freakout_phase = 0.0
        self.deadlines: List[str] = list(self.settings.get('deadlines', []))
        self.falling_stars: List[FallingStarParticle] = []
        self.star_spawn_timer = 0.0
        self.startup_greeting_timer = 2.0
        self.startup_greeting_shown = False
        apply_assemble(self.cubes, spread=30.0)

        # Foreground App & Fullscreen state
        self.game_allowlist = set(self.settings.get('game_allowlist', DEFAULT_GAME_ALLOWLIST))
        self.active_app_prop: Optional[str] = None

        # Drag & Click state
        self.drag_origin: Optional[QPoint] = None
        self.drag_start_global: Optional[QPoint] = None
        self.is_dragging = False
        self.drag_threshold = 6  # pixels to distinguish click vs drag
        self.last_mouse_pos: Optional[QPoint] = None
        self.drag_last_time: Optional[float] = None
        self.drag_velocity_x = 0.0
        self.drag_velocity_y = 0.0
        self.food_cubes = []
        self.gravity = None
        self.landing_elapsed = 1.0
        self.landing_duration = 0.80

        # Click & Heart reaction
        self.click_cooldown = 0.0
        self.hearts: List[HeartParticle] = []

        # Smooth color & alpha transitions (WP5)
        self.color_ctl = ColorController()
        self.next_stagger = None
        self._tray_color: Optional[str] = None
        self.planner = WalkPlanner()
        self.panic_timer = 0.0
        self.sweat_timer = 0.0
        self.offline_look_timer = 0.0
        self.wifi_flicker = [True] * 5
        self.wifi_flicker_timer = 0.0
        self.wifi_rebuild_timer = 0.0
        self.ring_phase = 0.0
        self._last_battery_say = -1e9
        self.full_since: Optional[float] = None
        self.late_reminder = ActiveReminders({'late': 1800.0})
        self.late_yawn_timer = 15.0

        # Time delta management
        self.last_tick_time = time.monotonic()

        # Canvas offsets to ground the pet nicely above the taskbar and center horizontally
        self.apply_pet_layout()
        apply_assemble(self.cubes, spread=float(self.width()))
        for c in self.cubes:
            c.delay = random.uniform(0.0, 0.9)
        screen = QApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.left() + 60, self.ground_y())

        # Render & physics loop (~60 FPS)
        self.fullscreen_poll = QTimer(self)
        self.fullscreen_poll.timeout.connect(self.poll_fullscreen)
        self.fullscreen_poll.start(180)
        self.fullscreen_hide = QTimer(self)
        self.fullscreen_hide.setSingleShot(True)
        self.fullscreen_hide.timeout.connect(self.hide)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

        # Slower telemetry polling timer (1 second) to keep GUI thread responsive
        self.telemetry_timer = QTimer(self)
        self.telemetry_timer.timeout.connect(self.sample_telemetry)
        self.telemetry_timer.start(1000)

        self.anchor_poll_timer = QTimer(self)
        self.anchor_poll_timer.timeout.connect(self.poll_edge_anchor)
        self.anchor_poll_timer.start(300)

        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self.save_current_settings)
        self.stats_timer.start(60000)

    def sample_telemetry(self):
        """Samples CPU, RAM, battery, and network metrics without blocking GUI thread."""
        snap = system_snapshot()
        self.cpu_val = snap['cpu']
        self.ram_val = snap['ram']

        # Update hysteresis for CPU panic and RAM burden
        self.is_cpu_panic = self.cpu_hysteresis.update(self.cpu_val)
        if self.ram_val >= 85.0:
            self.is_ram_burden = True
        elif self.ram_val < 80.0:
            self.is_ram_burden = False

        # Speed adjustment: slow gait under high RAM load
        self.speed = self.base_speed * 0.5 if self.is_ram_burden else self.base_speed

        # Battery & charging state (animate once on power-state change)
        mode, color = battery_visual(snap['battery'], snap['plugged'])
        self.power_mode = mode
        self.power_color = color
        if mode == 'full_gold':
            if self.full_since is None:
                self.full_since = time.monotonic()
        else:
            self.full_since = None
        if self.last_power_mode is not None and mode != self.last_power_mode:
            self.trigger_power_transition(mode, color)
        self.last_power_mode = mode

        # Update state context with telemetry and debounced network status
        self.state_context.update(snap)
        self.state_context['cpu_panic'] = self.is_cpu_panic
        self.state_context['online'] = self.network_monitor.online
        self.state_context['typing_rate'] = self.typing_monitor.rate()
        self.state_context['music'] = self.audio_monitor.is_playing
        self.state_context['music_level'] = self.audio_monitor.level

        # Poll completed downloads (stable file size check)
        self.download_watcher.poll_stable()

        # Poll USB removable drives every 3 seconds
        self.usb_poll_counter += 1
        if self.usb_poll_counter >= 3:
            self.usb_poll_counter = 0
            added, removed = self.usb_monitor.poll()
            if added:
                self.event_queue.push('usb_plug')
            if removed:
                self.event_queue.push('usb_unplug')

        # Check active-time health reminders (WP12: only active time at PC counts)
        now_rem = time.monotonic()
        dt_rem, self._last_rem_tick = now_rem - self._last_rem_tick, now_rem
        idle_sec = self.state_context.get('idle_seconds', 0.0)
        suppressed = bool(
            self.state_context.get('dnd')
            or self.state_context.get('fullscreen')
            or self.state_context.get('focus')
        )
        for kind in self.active_reminders.tick(dt_rem, idle_sec, suppressed):
            if not self.reminders_enabled.get(kind, True) or self.state_context.get('reminder'):
                continue
            self.state_context['reminder'] = kind
            self.reminder_timer = REMINDER_SECONDS.get(kind, 6.0)
            self.reminder_phase = 0.0
            self.say(REMINDER_TEXT.get(kind, 'Reminder'), lifetime=min(6.0, self.reminder_timer))
            if kind == 'water':
                apply_rain(self.cubes, intensity=6.0)
                for _ in range(8):
                    self.confetti_particles.append(
                        ConfettiParticle(
                            x=self.offset_x + 4.67 * self.pet_size,
                            y=self.offset_y + 1.11 * self.pet_size,
                            color=PALETTE['water']
                        )
                    )
            elif kind == 'break':
                apply_jump(self.cubes, impulse_y=-55.0)
                self.break_tap_remaining = 0.28
            elif kind == 'eyes':
                self.look_direction = 1

        # Foreground app context & fullscreen detection
        proc = active_process_name()
        self.active_app_prop = map_app_prop(proc, self.game_allowlist)

    def _sync_stats(self):
        self.mood, self.hunger = self.stats.mood, self.stats.hunger
        self.energy, self.xp, self.level = self.stats.energy, self.stats.xp, self.stats.level

    def _capture_legacy_stat_fields(self):
        """Keep public legacy stat attributes writable while using PetStats internally."""
        if not hasattr(self, 'stats'):
            return
        self.stats.mood = max(0.0, min(100.0, float(self.mood)))
        self.stats.hunger = max(0.0, min(100.0, float(self.hunger)))
        self.stats.energy = max(0.0, min(100.0, float(self.energy)))
        self.stats.xp = max(0, int(self.xp))
        if int(self.level) > self.stats.level:
            self.stats.xp = max(self.stats.xp, (int(self.level) - 1) ** 2 * 100)

    def update_personality(self, dt: float):
        """Simulate needs and reward active, non-idle coding time."""
        now = time.monotonic()
        elapsed = max(0.0, now - self._last_stats_tick)
        self._last_stats_tick = now
        self.stats.elapse_minutes(elapsed / 60.0)
        self.stats_save_elapsed += elapsed

        coding_now = bool(
            self.active_app_prop == 'laptop'
            and self.state_context.get('idle_seconds', 0.0) < 60.0
        )
        if coding_now:
            coding_elapsed = min(elapsed, 2.0)
            self.coding_elapsed_seconds += coding_elapsed
            self.coding_xp_remainder += coding_elapsed
            while self.coding_xp_remainder >= 60.0:
                before = self.stats.level
                self.stats.add_xp(1)
                self.coding_xp_remainder -= 60.0
                if self.stats.level > before:
                    self.on_level_up()
        self._coding_active = coding_now
        self._sync_stats()

        if self._level_up_timer > 0:
            self._level_up_timer = max(0.0, self._level_up_timer - dt)
        if self.timer_freakout_remaining > 0.0:
            self.timer_freakout_remaining = max(0.0, self.timer_freakout_remaining - dt)
            self.timer_freakout_phase += dt * 36.0
        suppressed = bool(
            self.state_context.get('dnd')
            or self.state_context.get('fullscreen')
            or self.state in (State.CRITICAL_BATTERY, State.CPU_PANIC, State.CHARGING, State.OFFLINE, State.REMINDER)
            or self.state_context.get('focus')
            or self.focus_timer.running
        )
        if self.random_event_remaining > 0 and not suppressed:
            self.random_event_remaining = max(0.0, self.random_event_remaining - dt)
            self.random_event_phase += dt * 3.0
            if self.random_event == 'standing_sleep':
                self.random_sleep_phase += dt * 2.0
            if not self.random_event_remaining:
                self.random_event = None

        if suppressed:
            self.random_event_timer = max(self.random_event_timer, 30.0)
        else:
            self.random_event_timer -= dt
            if self.random_event_timer <= 0 and self.random_event is None and self._level_up_timer <= 0:
                self.start_random_event()

        if self.anchor_climb:
            # Approximate peeking by fading the center as the pet reaches the title edge.
            target = self.anchor_target
            if target is not None and abs(self.y() - target.y()) <= 18:
                self.setWindowOpacity(0.82)
            else:
                self.setWindowOpacity(1.0)
        elif self.windowOpacity() != 1.0:
            self.setWindowOpacity(1.0)

    def on_level_up(self):
        self._level_up_timer = 2.5
        self._grid_growth_level = self.stats.level
        self._sync_stats()
        set_cubes_color(self.cubes, PALETTE['level_up'])
        extras = LEVEL_EXTRAS[min(3, max(1, int(self.level)))]
        target_shape = SLEEP_SHAPE if self.state == State.SLEEP else SHAPE
        self.cubes = morph_to_shape(self.cubes, target_shape, self.pet_size, extras)
        apply_burst(self.cubes, intensity=8.0)
        self.say(f"Level {self.stats.level}!")
        for _ in range(18):
            self.confetti_particles.append(
                ConfettiParticle(x=self.offset_x + 4.89 * self.pet_size, y=self.offset_y, color=PALETTE['level_up'])
            )

    def start_random_event(self):
        self.random_event = random.choice(('coin', 'butterfly', 'standing_sleep'))
        self.random_event_remaining = 4.0
        self.random_event_timer = random.uniform(120.0, 240.0)
        if self.random_event == 'coin':
            self.overlay_props.append(OverlayPropParticle([" ## ", "####", " ## "], self.offset_x + 4.22 * self.pet_size, self.offset_y - 3.11 * self.pet_size, PALETTE['coin'], lifetime=3.5))
        elif self.random_event == 'butterfly':
            self.overlay_props.append(OverlayPropParticle(["# # #", " ### ", "# # #"], self.offset_x + 4.22 * self.pet_size, self.offset_y - 3.33 * self.pet_size, PALETTE['butterfly'], lifetime=3.5))
        else:
            self.state_context['random_standing_sleep'] = True

    def say(self, text: str, lifetime: float = 4.0):
        if self.state_context.get('fullscreen'):
            return
        self.speech_bubble = SpeechBubble(text, lifetime=lifetime)

    def level_cubes(self):
        growth = max(self._grid_growth_level, int(getattr(self, 'level', 1)), self.stats.level if hasattr(self, 'stats') else 1)
        self._grid_growth_level = growth
        extras = LEVEL_EXTRAS[min(3, max(1, growth))]
        shape = SLEEP_SHAPE if getattr(self, 'state', None) == State.SLEEP else SHAPE
        return make_cubes(shape=shape, cell=self.pet_size, extras=extras)

    def ground_y(self):
        screen = self.screen() or QApplication.primaryScreen()
        return ground_window_y(screen.availableGeometry().bottom() + 1, self.pet_layout)

    def prop_position(self, shape, anchor='above'):
        lift = 4 if self._grid_growth_level >= 2 else 1
        return prop_origin(self.pet_layout, shape, self.prop_cell, anchor, lift)

    def update_edge_anchor_target(self):
        if self.is_dragging:
            return
        rect = self.foreground_rect
        if not self.edge_anchor_enabled or not rect or self.state_context.get('fullscreen'):
            if self.anchor_target is not None:
                self.anchor_target = None
                self.anchor_climb = False
                self.anchor_return_pos = self.taskbar_fallback_position()
            elif (not self.edge_anchor_enabled or self.anchor_target is None) and self.anchor_return_pos is None:
                self.anchor_return_pos = self.taskbar_fallback_position()
            self.anchor_climb = False
            return
        left, top, right, _bottom = rect
        screen = QApplication.screenAt(QPoint((left + right) // 2, top)) or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        # Sit over the upper center, leaving both titlebar corner controls clear.
        target_x = max(area.left(), min((left + right - self.width()) // 2, area.right() - self.width() + 1))
        target_y = max(area.top(), min(top - self.pet_layout.feet_bottom, ground_window_y(area.bottom() + 1, self.pet_layout)))
        if self.anchor_target == QPoint(target_x, target_y):
            return
        self.anchor_return_pos = None
        self.anchor_target = QPoint(target_x, target_y)
        self.anchor_climb = True

    def poll_edge_anchor(self):
        """Track the active app's top edge, including frequent size and position changes."""
        if not self.edge_anchor_enabled or self.is_dragging:
            return
        self.foreground_rect = eligible_foreground_window()
        self.update_edge_anchor_target()

    def taskbar_fallback_position(self) -> QPoint:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return self.pos()
        area = screen.availableGeometry()
        return QPoint(area.left() + 60, self.ground_y())

    def advance_edge_anchor(self, dt: float) -> bool:
        target = self.anchor_target or self.anchor_return_pos
        if target is None:
            return False
        dx, dy = target.x() - self.x(), target.y() - self.y()
        distance = math.hypot(dx, dy)
        anchor_speed = 520.0
        if distance <= max(2.0, anchor_speed * dt):
            self.move(target)
            # Retain the destination so anchored mode holds position instead of walking away.
            self.anchor_climb = False
            return True
        step = min(distance, anchor_speed * dt)
        self.move(self.x() + round(dx / distance * step), self.y() + round(dy / distance * step))
        return True

    def trigger_overlay_event(self, event_type: str):
        """Plays a short-lived overlay event (download, usb_plug, usb_unplug)."""
        if event_type == 'download':
            apply_burst(self.cubes)
            self.overlay_cooldown = 2.0
            self.overlay_color = PALETTE['download']
            apply_jump(self.cubes, impulse_y=-75.0)
            self.overlay_props.append(
                OverlayPropParticle(
                    PARCEL_SHAPE,
                    *self.prop_position(PARCEL_SHAPE),
                    color=PALETTE['download'],
                    cell_size=self.prop_cell,
                    lifetime=2.0,
                )
            )
            for _ in range(12):
                self.confetti_particles.append(
                    ConfettiParticle(
                        x=self.offset_x + 4.89 * self.pet_size,
                        y=self.offset_y + 0.56 * self.pet_size,
                        color=PALETTE['download'],
                    )
                )
        elif event_type == 'usb_plug':
            self.overlay_cooldown = 1.8
            self.overlay_color = PALETTE['usb']
            apply_wave(self.cubes, amplitude=10.0)
            self.overlay_props.append(
                OverlayPropParticle(
                    USB_SHAPE,
                    *self.prop_position(USB_SHAPE),
                    color=PALETTE['usb'],
                    cell_size=self.prop_cell,
                    lifetime=1.8,
                )
            )
        elif event_type == 'usb_unplug':
            self.overlay_cooldown = 1.5
            self.overlay_color = PALETTE['usb']
            apply_dissolve(self.cubes, intensity=4.0)
            for c in self.cubes[::5]:
                self.shed_particles.append(
                    ShedParticle(
                        x=self.offset_x + c.x,
                        y=self.offset_y + c.y,
                        color=PALETTE['usb'],
                    )
                )

    def trigger_power_transition(self, mode: str, color: str):
        """Triggers a one-shot animation when power state changes."""
        if mode == 'charging_fill':
            apply_jump(self.cubes, impulse_y=-70.0)
            self.lightning_particle = LightningParticle(
                x=self.offset_x + 3.89 * self.pet_size,
                y=self.offset_y - 2.78 * self.pet_size,
                color=color
            )
        elif mode == 'full_gold':
            apply_burst(self.cubes)
            apply_jump(self.cubes, impulse_y=-85.0)
        elif mode == 'cube_shed':
            for c in self.cubes[::6]:
                self.shed_particles.append(
                    ShedParticle(x=self.offset_x + c.x, y=self.offset_y + c.y, color=color)
                )
        elif mode == 'critical_flash':
            apply_squash(self.cubes, impulse_y=50.0)
            for c in self.cubes[::5]:
                self.shed_particles.append(
                    ShedParticle(x=self.offset_x + c.x, y=self.offset_y + c.y, color=color)
                )

    def advance_position(self, dt: float, speed_mult: float = 1.0) -> bool:
        """Moves window horizontally along taskbar; returns False if walking is suppressed."""
        if self.gravity is not None:
            return False
        if self.edge_anchor_enabled:
            if self.anchor_target is not None or self.anchor_return_pos is not None:
                self.advance_edge_anchor(dt)
            return False
        if self.is_paused:
            return False

        screen = self.screen()
        if not screen:
            return False
        area = screen.availableGeometry()

        next_x = self.x() + round(self.direction * self.speed * speed_mult * dt)
        max_x = area.right() - self.width() + 1
        if next_x < area.left() or next_x > max_x:
            self.direction *= -1
            clamped_x = max(area.left(), min(next_x, max_x))
            self.move(clamped_x, self.y())
        else:
            self.move(next_x, self.y())
        return True

    def advance_walk(self, dt: float, speed_mult: float = 1.0):
        if self.mood <= 25:
            speed_mult *= 0.65
        moved = self.advance_position(dt, speed_mult=speed_mult)
        if self.edge_anchor_enabled and not moved:
            for c in self.cubes:
                spring(c, c.home_x, c.home_y, dt)
            return
        if not moved:
            return
        # Caterpillar hop wave across columns (reverses with direction)
        self.walk_phase += dt * (9.0 if not self.is_ram_burden else 5.0) * speed_mult
        apply_walk_wave(self.cubes, self.walk_phase, self.direction, self.pet_size, dt=dt)
        if self.is_ram_burden:
            for c in self.cubes:
                if c.home_y < 2 * self.pet_size:
                    c.y += 1.0
        if self.active_app_prop == 'headphones':
            bounce = 3.0 * math.sin(self.offline_phase * 2.0)
            for c in self.cubes:
                c.y += bounce
        elif self.active_app_prop == 'globe' and self.state == State.IDLE:
            apply_orbit(self.cubes, self.ring_phase, radius=1.5, dt=dt)

    def advance_panic(self, dt: float):
        """CPU panic: 2x speed, jitter shake, scatter every 1.5s at >=99%, blue sweat drops."""
        self.advance_position(dt, speed_mult=2.0)
        amp = cpu_jitter_amplitude(self.cpu_val, self.pet_size)
        apply_shake(self.cubes, amp, dt)
        self.panic_timer -= dt
        if self.cpu_val >= 99.0 and self.panic_timer <= 0.0:
            apply_scatter(self.cubes, intensity=3.0)
            self.panic_timer = 1.5
        self.sweat_timer += dt
        if self.sweat_timer >= 0.33:
            self.sweat_timer = 0.0
            hx, hy = self.pet_layout.px(4.5, 1.0)
            self.confetti_particles.append(
                ConfettiParticle(x=hx, y=hy, color=PALETTE['water'])
            )

    def enter_low_battery(self, critical: bool):
        drop_cubes(self.cubes, 0.25 if critical else 0.12)
        apply_fall(self.cubes, intensity=4.0)
        now = time.monotonic()
        if now - self._last_battery_say > 600:
            self._last_battery_say = now
            self.say('Battery low. Plug me in!')

    def leave_low_battery(self):
        extras = LEVEL_EXTRAS[min(3, max(1, int(self.level)))]
        self.cubes = morph_to_shape(self.cubes, SHAPE, self.pet_size, extras)

    def advance_low_battery(self, dt: float, critical: bool = False):
        """Low/critical battery: ears droop; low battery walks at 60%, critical stands still."""
        if not critical:
            self.advance_position(dt, speed_mult=0.6)
        for c in self.cubes:
            droop = 0.4 * self.pet_size if c.home_y < 2 * self.pet_size else 0.0
            spring(c, c.home_x, c.home_y + droop, dt)

    def advance_charging(self, dt: float):
        """Charging: stands still while green fills bottom-up."""
        for c in self.cubes:
            spring(c, c.home_x, c.home_y, dt)

    def advance_offline(self, dt: float):
        """Offline: stands still, looks left/right every 0.8s, flickers Wi-Fi arcs (~3/s)."""
        self.offline_look_timer += dt
        if self.offline_look_timer >= 0.8:
            self.offline_look_timer = 0.0
            self.look_direction *= -1
        self.wifi_flicker_timer += dt
        if self.wifi_flicker_timer >= 0.33:
            self.wifi_flicker_timer = 0.0
            self.wifi_flicker = [random.random() < 0.65 for _ in range(5)]
        for c in self.cubes:
            spring(c, c.home_x, c.home_y, dt)

    def advance_pomodoro(self, dt: float):
        """Pomodoro focus: walks calmly at 60% speed."""
        self.advance_walk(dt, speed_mult=0.6)

    def advance_sleep(self, dt: float):
        """White loaf posture with gentle breathing and floating Z cubes."""
        self.sleep_phase += dt * 2.5

        # Loaf posture: already sits low in SLEEP_SHAPE, keep gentle breathing
        for c in self.cubes:
            target_y = c.home_y + 1.5 * math.sin(self.sleep_phase)
            spring(c, c.home_x, target_y, dt, k=60.0, damping=10.0)

        # Spawn Z particles periodically
        self.z_spawn_timer += dt
        if self.z_spawn_timer >= 0.8:
            self.z_spawn_timer = 0.0
            self.z_particles.append(ZParticle(x=self.offset_x + 4.44 * self.pet_size, y=self.offset_y - 2.22 * self.pet_size))

        # Update active Z particles
        self.z_particles = [z for z in self.z_particles if z.update(dt)]

    def update_physics(self, dt: float):
        if self.state == State.HIDDEN:
            for cube in self.cubes:
                cube.x += cube.vx * dt
                cube.y += cube.vy * dt
                cube.alpha = max(cube.target_alpha, cube.alpha - dt / 0.7)
            while len(self.event_queue):
                self.event_queue.pop()
            return
        self.update_personality(dt)
        now_hour = datetime.now().hour
        speed_factor = time_speed_factor(now_hour)
        self.idle_phase += dt * 2.4 * speed_factor
        if self.state not in (State.DND, State.SLEEP):
            self.blink_timer -= dt
            if self.blink_timer <= 0 and self.blink_remaining <= 0:
                self.blink_remaining = 0.16
                self.blink_timer = random.uniform(2.5, 6.0)
            self.blink_remaining = max(0.0, self.blink_remaining - dt)
            self.look_timer -= dt
            if self.look_timer <= 0:
                self.look_direction = random.choice((-1, 1))
                self.look_timer = random.uniform(1.5, 3.5)
        self.yawn_remaining = max(0.0, self.yawn_remaining - dt)
        self.break_tap_remaining = max(0.0, getattr(self, 'break_tap_remaining', 0.0) - dt)
        if self.speech_bubble and not self.speech_bubble.update(dt):
            self.speech_bubble = None
        # Update click cooldown and reset color if needed
        if self.click_cooldown > 0:
            self.click_cooldown = max(0.0, self.click_cooldown - dt)

        for food in self.food_cubes:
            food.y += food.vy * dt
            food.vy += self.pet_size * 36 * dt
        self.food_cubes = [food for food in self.food_cubes if food.y < food.home_y]
        self.hearts = [heart for heart in self.hearts if heart.update(dt)]

        # Update battery/charging particles & overlay particles
        self.shed_particles = [p for p in self.shed_particles if p.update(dt)]
        self.confetti_particles = [p for p in self.confetti_particles if p.update(dt)]
        self.overlay_props = [p for p in self.overlay_props if p.update(dt)]
        if self.lightning_particle:
            if not self.lightning_particle.update(dt):
                self.lightning_particle = None

        if self.overlay_cooldown > 0:
            self.overlay_cooldown = max(0.0, self.overlay_cooldown - dt)
            if self.overlay_cooldown == 0.0:
                self.overlay_color = None
        elif (
            self.state not in (State.HIDDEN, State.DND, State.CRITICAL_BATTERY, State.CPU_PANIC)
            and not self.state_context.get('focus')
            and len(self.event_queue) > 0
        ):
            nxt = self.event_queue.pop()
            if nxt is not None:
                self.trigger_overlay_event(nxt[0])

        # Active reminder countdown
        if self.state == State.REMINDER:
            self.reminder_timer -= dt
            self.reminder_phase += dt * 5.0
            if self.reminder_timer <= 0.0:
                self.state_context['reminder'] = None
                self.reminder_timer = 0.0

        if self.startup_greeting_timer > 0:
            self.startup_greeting_timer = max(0.0, self.startup_greeting_timer - dt)
            if self.startup_greeting_timer == 0 and not self.startup_greeting_shown:
                self.startup_greeting_shown = True
                now_dt = datetime.now()
                self.say(f"{greeting(now_dt.hour)} {now_dt.strftime('%a %d %b')}")

        # Pomodoro focus/break completion check
        completed_mode = self.focus_timer.check_completed()
        if completed_mode == 'focus':
            self.trigger_timer_freakout()
            apply_jump(self.cubes, impulse_y=-95.0)
            for _ in range(30):
                self.confetti_particles.append(
                    ConfettiParticle(
                        x=self.offset_x + self.pet_size * random.uniform(1, 9),
                        y=self.offset_y + self.pet_size * random.uniform(-2, 4),
                        color=random.choice((PALETTE['level_up'], PALETTE['cpu_panic'], PALETTE['click'])),
                    )
                )
            self.focus_timer.start_break()
            self.state_context['focus'] = True
        elif completed_mode == 'break':
            self.trigger_timer_freakout()
            apply_jump(self.cubes, impulse_y=-75.0)
            for _ in range(24):
                self.confetti_particles.append(
                    ConfettiParticle(
                        x=self.offset_x + self.pet_size * random.uniform(1, 9),
                        y=self.offset_y + self.pet_size * random.uniform(-2, 4),
                        color=random.choice((PALETTE['focus_break_color'], PALETTE['charging'], PALETTE['level_up'])),
                    )
                )
            self.state_context['focus'] = False

        # Late-night falling stars, yawn (any non-SLEEP state), and 30m sleep nag
        if is_late_night(now_hour) and self.state not in (State.HIDDEN, State.DND, State.SLEEP):
            if self.yawn_remaining <= 0 and random.random() < dt * 0.035:
                self.yawn_remaining = 1.2
            self.star_spawn_timer += dt
            if self.star_spawn_timer >= 2.5:
                self.star_spawn_timer = 0.0
                self.falling_stars.append(
                    FallingStarParticle(x=self.offset_x + 9.44 * self.pet_size, y=self.offset_y - 3.89 * self.pet_size)
                )
            idle = self.state_context.get('idle_seconds', 0.0)
            suppressed = bool(self.state_context.get('dnd') or self.state_context.get('fullscreen'))
            if self.late_reminder.tick(dt, idle, suppressed):
                self.say('It is late. Sleep soon!')
        self.falling_stars = [s for s in self.falling_stars if s.update(dt)]

        self.flash_phase += dt * 8.0
        self.offline_phase += dt * 3.5
        self.ring_phase += dt * 1.5
        if self.wifi_rebuild_timer > 0.0:
            self.wifi_rebuild_timer = max(0.0, self.wifi_rebuild_timer - dt)
        music_level = self.audio_monitor.level
        music_beat = self.audio_monitor.beat
        music_bpm = self.audio_monitor.bpm
        self.music_phase += dt * (5.0 + music_level * 12.0)
        if self.audio_monitor.is_playing:
            # Beat energy speeds up the shared X/Y dance arc; quiet passages
            # keep a slower, steady sway.
            dance_rate = math.pi * music_bpm / 60.0 if music_bpm > 0 else (1.2 + music_beat * music_beat * 8.5)
            self.music_dance_phase += dt * dance_rate

        # Determine visual color based on state, click, and telemetry (WP5 + WP7 priority order)
        wanted = None
        if self.is_dragging:
            wanted = PALETTE['drag']
        elif self.timer_freakout_remaining > 0.0:
            freakout_colors = (PALETTE['cpu_panic'], PALETTE['click'], PALETTE['level_up'])
            color_index = int(self.timer_freakout_phase * 0.35) % len(freakout_colors)
            wanted = freakout_colors[color_index]
        elif self.click_cooldown <= 0:
            if self.overlay_cooldown > 0 and self.overlay_color:
                wanted = self.overlay_color
            elif self.state == State.DND:
                wanted = PALETTE['gray']
            elif self.state == State.CRITICAL_BATTERY:
                wanted = PALETTE['battery_critical_visual'] if math.sin(self.flash_phase) > 0 else PALETTE['flash_red_dark']
            elif self.state == State.CPU_PANIC or self.is_cpu_panic:
                wanted = PALETTE['cpu_panic']
            elif self.state == State.LOW_BATTERY:
                wanted = PALETTE['battery_shed_visual']
            elif self.state == State.CHARGING:
                if self.power_mode == 'full_gold':
                    if self.full_since is None:
                        self.full_since = time.monotonic()
                    if time.monotonic() - self.full_since < 4.0:
                        wanted = PALETTE['level_up']
                    else:
                        pulse = 0.25 * (0.5 + 0.5 * math.sin(time.monotonic() * math.pi))
                        wanted = lerp_hex(PALETTE['charging'], PALETTE['white'], pulse)
                else:
                    wanted = self.power_color
            elif self.state == State.OFFLINE:
                wanted = PALETTE['offline']
            elif self.state == State.REMINDER:
                r_type = self.state_context.get('reminder')
                if r_type == 'break':
                    wanted = PALETTE['break']
                elif r_type == 'water':
                    wanted = PALETTE['water']
                elif r_type == 'eyes':
                    wanted = PALETTE['eyes']
            elif self.state == State.SLEEP:
                wanted = PALETTE['sleep']
            elif self.state == State.POMODORO:
                wanted = PALETTE['focus'] if self.focus_timer.mode == 'focus' else PALETTE['focus_break_color']
            elif self.state == State.MUSIC:
                pass  # Equalizer sets colors directly
            elif self.state == State.TYPING:
                wanted = PALETTE['typing']
            elif self.cpu_val >= 70.0:
                wanted = PALETTE['cpu_warm']
            elif self.state == State.IDLE:
                wanted = PALETTE['idle']
            elif self._level_up_timer > 0:
                wanted = PALETTE['level_up']
            elif self.mood <= 25:
                wanted = PALETTE['bored']
            elif self.focus_timer.running:
                wanted = PALETTE['focus'] if self.focus_timer.mode == 'focus' else PALETTE['focus_break_color']
            elif self.active_app_prop in APP_COLORS:
                wanted = APP_COLORS[self.active_app_prop]
            else:
                wanted = time_palette(now_hour)

        if wanted is not None:
            self.color_ctl.update(self.cubes, wanted, self.next_stagger, self.pet_size)
            self.next_stagger = None
            if wanted != self._tray_color and getattr(self, 'tray', None) is not None:
                self._tray_color = wanted
                self.tray.setIcon(make_cube_icon(wanted))

        # State-dependent physics update
        if self.is_dragging:
            self.anchor_climb = False
            if self.windowOpacity() != 1.0:
                self.setWindowOpacity(1.0)
            velocity = math.hypot(self.drag_velocity_x, self.drag_velocity_y)
            if velocity > 1.0 and self.cubes:
                min_x = min(c.home_x for c in self.cubes)
                max_x = max(c.home_x for c in self.cubes)
                min_y = min(c.home_y for c in self.cubes)
                max_y = max(c.home_y for c in self.cubes)
                center_x = (min_x + max_x) * 0.5
                center_y = (min_y + max_y) * 0.5
                extent = max(1.0, math.hypot(max_x - min_x, max_y - min_y) * 0.5)
                direction_x = self.drag_velocity_x / velocity
                direction_y = self.drag_velocity_y / velocity
                trail = min(48.0, velocity * 0.10)
                for c in self.cubes:
                    projection = ((c.home_x - center_x) * direction_x + (c.home_y - center_y) * direction_y) / extent
                    trailing_weight = max(0.0, min(1.0, 0.5 - projection * 0.5))
                    target_x = c.home_x - direction_x * trail * trailing_weight
                    target_y = c.home_y - direction_y * trail * trailing_weight
                    spring(c, target_x, target_y, dt, k=54.0, damping=9.5)
            else:
                for c in self.cubes:
                    spring(c, c.home_x, c.home_y, dt, k=54.0, damping=9.5)
            decay = math.exp(-5.0 * dt)
            self.drag_velocity_x *= decay
            self.drag_velocity_y *= decay
        elif self.timer_freakout_remaining > 0.0 and self.state != State.HIDDEN:
            # High-frequency, high-amplitude cube jitter makes timer completion unmistakable.
            for index, cube in enumerate(self.cubes):
                phase = self.timer_freakout_phase * 1.35 + index * 2.37
                amplitude = 10.0 + 5.0 * abs(math.sin(phase * 0.23))
                cube.x = cube.home_x + math.sin(phase) * amplitude
                cube.y = cube.home_y + math.cos(phase * 1.13) * amplitude
                cube.vx = 0.0
                cube.vy = 0.0
        elif self.landing_elapsed < self.landing_duration:
            self.landing_elapsed = min(self.landing_duration, self.landing_elapsed + dt)
            min_y = min((c.home_y for c in self.cubes), default=0.0)
            max_y = max((c.home_y for c in self.cubes), default=0.0)
            center_y = (min_y + max_y) * 0.5
            row_extent = max(1.0, max_y - min_y)
            for c in self.cubes:
                row_progress = (c.home_y - min_y) / row_extent
                elapsed = self.landing_elapsed
                if elapsed < 0.10:
                    target_y = center_y + (c.home_y - center_y) * 0.58 + 8.0
                elif elapsed < 0.20:
                    bounce = math.sin(math.pi * (elapsed - 0.10) / 0.10) * 9.0
                    target_y = c.home_y - bounce
                else:
                    settle_start = 0.20 + row_progress * 0.34
                    settle_elapsed = elapsed - settle_start
                    if settle_elapsed < 0.0:
                        target_y = c.home_y + 1.0
                    elif settle_elapsed < 0.18:
                        bounce = math.sin(math.pi * settle_elapsed / 0.18) * 3.5
                        target_y = c.home_y - bounce
                    else:
                        target_y = c.home_y
                spring(c, c.home_x, target_y, dt, k=100.0, damping=15.0)
        elif self.edge_anchor_enabled and self.state != State.HIDDEN:
            self.advance_walk(dt)
        elif self.state == State.DND:
            # Gray compact DND posture
            for c in self.cubes:
                spring(c, c.home_x * 0.9 + 4.0, c.home_y * 0.9 + 6.0, dt)
        elif self.state == State.CRITICAL_BATTERY:
            self.advance_low_battery(dt, critical=True)
        elif self.state == State.CPU_PANIC:
            self.advance_panic(dt)
        elif self.state == State.LOW_BATTERY:
            self.advance_low_battery(dt, critical=False)
        elif self.state == State.CHARGING:
            self.advance_charging(dt)
        elif self.state == State.OFFLINE:
            self.advance_offline(dt)
        elif self.state == State.REMINDER:
            r_type = self.state_context.get('reminder')
            if r_type == 'break':
                # Warm-orange stretch posture
                stretch = 1.0 + 0.25 * abs(math.sin(self.reminder_phase))
                tap = 2.0 * abs(math.sin(self.reminder_phase * 3.5)) if self.break_tap_remaining > 0 else 0.0
                for c in self.cubes:
                    spring(c, c.home_x, c.home_y * stretch - (stretch - 1.0) * 18.0 + tap, dt)
            elif r_type == 'eyes':
                self.look_direction = 1
                # Gentle blink compression periodically
                blink = 0.45 if math.sin(self.reminder_phase * 1.5) > 0.7 else 1.0
                for c in self.cubes:
                    spring(c, c.home_x, 27.0 + (c.home_y - 27.0) * blink, dt)
            else:
                for c in self.cubes:
                    spring(c, c.home_x, c.home_y, dt)
        elif self.state == State.SLEEP:
            self.advance_sleep(dt)
        elif (
            self.random_event == 'standing_sleep'
            and self.state_context.get('random_standing_sleep')
            and self.random_event_remaining > 0
            and self.state not in (State.HIDDEN, State.DND, State.CRITICAL_BATTERY, State.CPU_PANIC, State.LOW_BATTERY, State.CHARGING, State.OFFLINE, State.REMINDER)
            and not self.state_context.get('focus')
        ):
            for c in self.cubes:
                spring(c, c.home_x, c.home_y + 3.0 + 1.5 * math.sin(self.random_sleep_phase), dt)
        elif self.state == State.POMODORO:
            self.advance_pomodoro(dt)
        elif self.state == State.MUSIC:
            apply_equalizer_dance(self.cubes, self.music_phase, intensity=music_level, dt=dt, beat=music_beat, dance_phase=self.music_dance_phase, bpm=music_bpm)
        elif self.state == State.TYPING:
            apply_ripple(self.cubes, self.music_phase, speed=self.state_context.get('typing_rate', 0.0), dt=dt)
        elif self.state == State.IDLE:
            apply_idle_face(self.cubes, self.idle_phase, 0, dt)
        elif self.state == State.WALK and not self.is_paused:
            self.advance_walk(dt, speed_mult=speed_factor)
        else:
            # Idle spring settling to home coordinates
            for c in self.cubes:
                spring(c, c.home_x, c.home_y, dt)

        self.set_belly_alpha()
        # Charging keeps its motion and lightning overlay while music colors the body.
        if self.state in (State.MUSIC, State.CHARGING) and self.audio_monitor.is_playing and not self.is_dragging:
            set_equalizer_colors(self.cubes)
            self.color_ctl.current = None
        else:
            ease_colors(self.cubes, dt)
        ease_alpha(self.cubes, dt)

    def poll_fullscreen(self):
        self.state_context['fullscreen'] = is_fullscreen_active(int(self.winId()))

    def tick(self):
        now = time.monotonic()
        dt = min(max(now - self.last_tick_time, 0.001), 0.04)
        self.last_tick_time = now

        # Update idle monitor and evaluate central state machine
        self.state_context['music'] = self.audio_monitor.is_playing
        self.state_context['music_level'] = self.audio_monitor.level
        if not self.is_dragging or self.state_context.get('fullscreen'):
            current_idle = idle_seconds()
            self.state_context['idle_seconds'] = current_idle
            self.state_context['walking'] = (not self.is_paused) and self.planner.update()
            new_state = resolve(self.state_context)
            if new_state != self.state:
                self.transition_state(self.state, new_state)
                self.state = new_state

        if self.is_dragging or (self.edge_anchor_enabled and self.anchor_target is not None):
            self.gravity = None
        if self.gravity is not None and self.state != State.HIDDEN:
            y, landed = self.gravity.step(dt)
            self.move(self.x(), round(y))
            if landed:
                self.gravity = None
                self.landing_elapsed = 0.0
        self.update_physics(dt)
        self.update()

    def transition_state(self, old_state: State, new_state: State):
        """Handles transitions between states."""
        # Fullscreen hide / show handling
        if new_state == State.HIDDEN:
            self.speech_bubble = None
            self.state_context['reminder'] = None
            apply_dissolve(self.cubes, intensity=1.0)
            for cube in self.cubes:
                cube.vy = -abs(cube.vy) - 12
                cube.target_alpha = 0.0
            self.fullscreen_hide.start(700)
        elif old_state == State.HIDDEN:
            self.fullscreen_hide.stop()
            for cube in self.cubes:
                cube.alpha = cube.target_alpha = 1.0
            self.show()
            apply_assemble(self.cubes, spread=28.0)

        # Entering/leaving low or critical battery
        low_states = (State.LOW_BATTERY, State.CRITICAL_BATTERY)
        if new_state in low_states and old_state not in low_states:
            self.enter_low_battery(new_state == State.CRITICAL_BATTERY)
        elif old_state in low_states and new_state not in low_states and new_state != State.SLEEP:
            self.leave_low_battery()

        # Entering Charging: bottom-up green fill stagger
        if new_state == State.CHARGING:
            self.next_stagger = 'bottom_up'

        # Entering Sleep: morph into loaf shape
        extras = LEVEL_EXTRAS[min(3, max(1, int(self.level)))]
        if new_state == State.SLEEP:
            self.sleep_phase = 0.0
            self.z_spawn_timer = 0.0
            self.z_particles.clear()
            self.cubes = morph_to_shape(self.cubes, SLEEP_SHAPE, self.pet_size, extras)

        # Waking from Sleep: clear Z particles, rebuild normal shape & flood color from eyes
        if old_state == State.SLEEP and new_state != State.SLEEP:
            self.z_particles.clear()
            self.cubes = morph_to_shape(self.cubes, SHAPE, self.pet_size, extras)
            self.next_stagger = 'from_eyes'

        # Restored from Offline: rebuild Wi-Fi arcs, cyan burst + confetti + speech
        if old_state == State.OFFLINE and new_state not in (State.OFFLINE, State.HIDDEN):
            self.wifi_rebuild_timer = 0.75
            apply_assemble(self.cubes, spread=28.0)
            apply_burst(self.cubes, intensity=8.0)
            for _ in range(16):
                self.confetti_particles.append(
                    ConfettiParticle(
                        x=self.offset_x + 4.5 * self.pet_size,
                        y=self.offset_y + 2.0 * self.pet_size,
                        color=PALETTE['walk'],
                    )
                )
            self.say('Back online!')

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            for c in self.cubes:
                c.delay = 0.0
            self.drag_origin = e.globalPosition().toPoint() - self.pos()
            self.drag_start_global = e.globalPosition().toPoint()
            self.last_mouse_pos = e.globalPosition().toPoint()
            self.drag_last_time = time.monotonic()
            self.drag_velocity_x = 0.0
            self.drag_velocity_y = 0.0
            self.is_dragging = False

    def mouseMoveEvent(self, e):
        if self.drag_origin is not None:
            current_pos = e.globalPosition().toPoint()
            if not self.is_dragging and self.drag_start_global is not None:
                distance = (current_pos - self.drag_start_global).manhattanLength()
                if distance >= self.drag_threshold:
                    self.is_dragging = True
                    self.landing_elapsed = self.landing_duration
                    set_cubes_color(self.cubes, PALETTE['drag'])

            if self.is_dragging:
                # Smooth pointer velocity drives a restrained directional spring trail.
                if self.last_mouse_pos is not None:
                    now = time.monotonic()
                    sample_dt = max(0.008, min(0.08, now - (self.drag_last_time or now)))
                    dx = float(current_pos.x() - self.last_mouse_pos.x())
                    dy = float(current_pos.y() - self.last_mouse_pos.y())
                    target_vx = max(-1200.0, min(1200.0, dx / sample_dt))
                    target_vy = max(-1200.0, min(1200.0, dy / sample_dt))
                    blend = 1.0 - math.exp(-18.0 * sample_dt)
                    self.drag_velocity_x += (target_vx - self.drag_velocity_x) * blend
                    self.drag_velocity_y += (target_vy - self.drag_velocity_y) * blend
                    self.drag_last_time = now
                self.last_mouse_pos = current_pos
                self.move(current_pos - self.drag_origin)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self.is_dragging:
                # Drag end: trigger landing squash bounce
                self.is_dragging = False
                self.landing_elapsed = self.landing_duration
                self.drag_velocity_x = 0.0
                self.drag_velocity_y = 0.0
                if self.edge_anchor_enabled:
                    self.foreground_rect = eligible_foreground_window()
                    self.update_edge_anchor_target()
                color = PALETTE['sleep'] if self.state == State.SLEEP else PALETTE['walk']
                set_cubes_color(self.cubes, color)
                if not (self.edge_anchor_enabled and self.anchor_target is not None):
                    self.gravity = Gravity(self.y(), self.ground_y())
            elif self.drag_origin is not None:
                # Click event: jump + pink heart reaction
                self.on_pet_clicked()

            self.drag_origin = None
            self.drag_start_global = None
            self.last_mouse_pos = None
            self.drag_last_time = None

    def on_pet_clicked(self):
        """React to user click: pink color, jump spring, and floating heart."""
        self.click_cooldown = 0.5
        set_cubes_color(self.cubes, PALETTE['click'])
        apply_jump(self.cubes, impulse_y=-100.0)

        # Burst hearts from the creature center.
        self.spawn_heart_burst()
        self.say(random.choice((
            'Hello!',
            'That tickles!',
            'Let’s play!',
            'Nice to see you!',
            'Boop!',
            'You made me smile!',
            'Again, please!',
            'I like that!',
            'Hehe, stop!',
            'You are fun!',
            'A little cuddle?',
            'Wheee!',
        )))

    def spawn_heart_burst(self):
        """Burst small pixel hearts outward from the pet's center."""
        count = 10
        center_x, center_y = self.pet_layout.px(4.5, 3.5)
        burst = []
        for index in range(count):
            angle = (2.0 * math.pi * index / count) + random.uniform(-0.14, 0.14)
            speed = random.uniform(78.0, 128.0)
            burst.append(HeartParticle(
                x=center_x + random.uniform(-2.0, 2.0),
                y=center_y + random.uniform(-2.0, 2.0),
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                lifetime=random.uniform(0.72, 1.0),
                cell_size=2,
            ))
        self.hearts = (self.hearts + burst)[-50:]

    # --- Task 2.4 & 4.1 Context Menu and Action Handlers ---
    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(
            'QMenu { background: #101010; border: 1px solid #444; padding: 6px; }'
            'QMenu::item { background: transparent; color: #f2f2f2; padding: 7px 24px; }'
            'QMenu::item:selected { background: #333333; color: #ffffff; }'
            'QMenu::separator { height: 1px; background: #444444; margin: 4px 8px; }'
        )
        menu.addAction('Feed', self.feed_pet)
        menu.addAction('Play', self.play_with_pet)

        if self.focus_timer.running:
            menu.addAction('Pause Timer', self.start_focus)
            menu.addAction('Stop Timer', self.stop_focus)
        elif 0 < self.focus_timer.seconds_left() < self.focus_timer.total_duration:
            menu.addAction('Resume Timer', self.start_focus)
            menu.addAction('Stop Timer', self.stop_focus)
        else:
            menu.addAction('Start Timer', self.start_focus)

        menu.addAction('Settings', self.open_settings)
        menu.addSeparator()
        pause_label = 'Resume' if self.is_paused else 'Pause'
        menu.addAction(pause_label, self.toggle_pause)
        menu.addSeparator()
        menu.addAction('Quit', QApplication.quit)
        menu.exec(event.globalPos())

    def set_belly_alpha(self):
        """Sets belly cubes' target_alpha from hunger level (flashing at >=85)."""
        if self.food_cubes:
            return
        if self.hunger >= 85:
            alpha = 0.25 if math.sin(self.flash_phase) > 0 else 0.6
        elif self.hunger >= 70:
            alpha = 0.25
        else:
            alpha = 1.0
        for c in self.cubes:
            if c.kind == 'belly' and c.target_alpha > 0:
                c.target_alpha = alpha

    def feed_pet(self):
        """Feed action handler: drop 3 food cubes into belly with rain, restore belly alpha."""
        self.stats.feed()
        self._sync_stats()
        belly = [c for c in self.cubes if c.kind == 'belly' and c.target_alpha > 0]
        self.food_cubes = [Cube(c.home_x, c.home_y, c.home_x, c.home_y - 4 * self.pet_size,
                               color=PALETTE['level_up']) for c in belly[:3]]
        apply_rain(self.food_cubes, intensity=self.pet_size * 6)
        self.spawn_heart_burst()
        self.say('Yum, thank you!')

    def play_with_pet(self):
        """Play action handler (wired to jump and heart reaction)."""
        self.stats.play()
        self._sync_stats()
        self.on_pet_clicked()

    def start_focus(self):
        """Starts, pauses, or resumes the focus timer."""
        if self.focus_timer.running:
            self.focus_timer.pause()
            self.state_context['focus'] = False
        elif 0 < self.focus_timer.seconds_left() < self.focus_timer.total_duration:
            self.focus_timer.resume()
            self.state_context['focus'] = True
        else:
            self.focus_timer.reset('focus')
            self.focus_timer.start()
            self.state_context['focus'] = True

    def trigger_timer_freakout(self):
        """Play a prominent, short timer-finished reaction."""
        apply_burst(self.cubes)
        self.timer_freakout_remaining = 5.0
        self.timer_freakout_phase = 0.0
        self.say("TIME'S UP!", lifetime=4.0)

    def stop_focus(self):
        """Stops and resets the focus timer."""
        self.focus_timer.reset('focus')
        self.state_context['focus'] = False

    def apply_pet_layout(self):
        self.prop_cell = max(1, round(self.pet_size * 0.45))
        self.pet_layout = pet_layout(self.pet_size)
        self.offset_x = self.pet_layout.off_x
        self.offset_y = self.pet_layout.off_y
        self.resize(self.pet_layout.win_w, self.pet_layout.win_h)

    def set_pet_size(self, size: int):
        """Updates pet cube grid cell size live with bounds [2, 14]."""
        clamped = max(2, min(14, int(size)))
        if clamped != self.pet_size:
            self.pet_size = clamped
            self.apply_pet_layout()
            if not self._custom_cubes:
                self.cubes = self.level_cubes()
            self.update_edge_anchor_target()
            if not self.anchor_target and not self.is_dragging:
                self.move(self.x(), self.ground_y())

    def set_pet_speed(self, speed: float):
        """Updates base walking speed live with bounds [16, 96]."""
        clamped = max(16.0, min(96.0, float(speed)))
        self.base_speed = clamped
        self.speed = clamped * 0.5 if self.is_ram_burden else clamped

    def set_dnd(self, enabled: bool):
        """Enables or disables Do Not Disturb mode."""
        self.state_context['dnd'] = bool(enabled)
        if hasattr(self, 'tray') and self.tray and hasattr(self.tray, 'action_dnd'):
            self.tray.action_dnd.setChecked(bool(enabled))

    def set_keep_still(self, enabled: bool):
        """Enable or disable persistent still mode and update the state machine."""
        self.is_paused = bool(enabled)
        self.state_context['walking'] = not self.is_paused

    def save_current_settings(self):
        """Persists current preferences and stats atomically to AppData."""
        if hasattr(self, 'stats'):
            self._capture_legacy_stat_fields()
            self._sync_stats()
        data = {
            'pet_size': self.pet_size,
            'keep_still': bool(self.is_paused),
            'speed': self.base_speed,
            'focus_timer_minutes': self.focus_timer_minutes,
            'dnd': bool(self.state_context.get('dnd', False)),
            'autostart': self.autostart,
            'deadlines': list(self.deadlines),
            'mood': self.mood,
            'hunger': self.hunger,
            'energy': self.energy,
            'xp': self.xp,
            'level': self.level,
            'reminders': dict(self.reminders_enabled),
            'game_allowlist': sorted(self.game_allowlist),
            'typing_monitoring': bool(self.typing_monitor.enabled),
            'music_monitoring': bool(self.audio_monitor.enabled),
            'coding_elapsed_seconds': self.coding_elapsed_seconds,
            'edge_anchor_enabled': self.edge_anchor_enabled,
        }
        save_settings(data, path=self.settings_path)

    def open_settings(self):
        """Opens the Settings dialog and persists changes atomically on accept."""
        from app.settings import SettingsDialog
        from app.tray import set_autostart, get_autostart_command

        snapshot = {
            'pet_size': self.pet_size,
            'keep_still': bool(self.is_paused),
            'speed': self.base_speed,
            'focus_timer_minutes': self.focus_timer_minutes,
            'dnd': bool(self.state_context.get('dnd', False)),
            'autostart': self.autostart,
            'deadlines': list(self.deadlines),
            'reminders': dict(self.reminders_enabled),
            'typing_monitoring': bool(self.typing_monitor.enabled),
            'music_monitoring': bool(self.audio_monitor.enabled),
            'edge_anchor_enabled': self.edge_anchor_enabled,
        }
        dlg = SettingsDialog(self, snapshot)
        if dlg.exec():
            updated = dlg.collect_settings()
            self.set_pet_size(updated['pet_size'])
            self.set_pet_speed(updated['speed'])
            self.focus_timer_minutes = max(1, min(180, int(updated['focus_timer_minutes'])))
            self.focus_timer.focus_duration = self.focus_timer_minutes * 60.0
            if not self.focus_timer.running and self.focus_timer.mode == 'focus':
                self.focus_timer.reset('focus')
            self.set_dnd(updated['dnd'])
            self.set_keep_still(updated['keep_still'])
            self.deadlines = updated['deadlines']
            self.reminders_enabled = updated['reminders']
            self.typing_monitor.set_enabled(updated['typing_monitoring'])
            self.audio_monitor.set_enabled(updated['music_monitoring'])
            self.edge_anchor_enabled = bool(updated['edge_anchor_enabled'])
            if not self.edge_anchor_enabled:
                self.anchor_target = None
                self.anchor_return_pos = self.taskbar_fallback_position()
            else:
                self.foreground_rect = eligible_foreground_window()
                self.update_edge_anchor_target()
            if updated['autostart'] != self.autostart:
                self.autostart = updated['autostart']
                try:
                    set_autostart(self.autostart, get_autostart_command())
                except OSError:
                    pass
            self.save_current_settings()
        else:
            # Revert live previews if cancelled
            self.set_pet_size(snapshot['pet_size'])
            self.set_pet_speed(snapshot['speed'])
            self.set_dnd(snapshot['dnd'])
            self.set_keep_still(snapshot['keep_still'])
            self.typing_monitor.set_enabled(snapshot['typing_monitoring'])
            self.audio_monitor.set_enabled(snapshot['music_monitoring'])
            self.edge_anchor_enabled = bool(snapshot['edge_anchor_enabled'])

    def toggle_pause(self):
        """Pauses or resumes pet autonomous movement."""
        self.set_keep_still(not self.is_paused)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self.state == State.HIDDEN:
            size = max(1, self.pet_size - 1)
            for cube in self.cubes:
                color = QColor(cube.color)
                color.setAlphaF(cube.alpha)
                painter.fillRect(int(cube.x) + self.offset_x, int(cube.y) + self.offset_y, size, size, color)
            return

        # Draw floating sleep Z particles if asleep
        if self.state == State.SLEEP:
            z_color = QColor(PALETTE['sleep'])
            for z in self.z_particles:
                if z.opacity > 0:
                    z_color.setAlphaF(z.opacity)
                    z_cell = 3
                    for zy, zrow in enumerate(Z_SHAPE):
                        for zx, zch in enumerate(zrow):
                            if zch == '#':
                                px = int(z.x + zx * z_cell)
                                py = int(z.y + zy * z_cell)
                                painter.fillRect(px, py, z_cell, z_cell, z_color)

        # Draw charging lightning particle (one-shot) or persistent bolt while CHARGING
        if self.state == State.CHARGING:
            l_color = QColor(PALETTE['charging_visual'])
            l_cell = self.prop_cell
            lx_base, ly_base = self.prop_position(LIGHTNING_SHAPE, 'above')
            for ly, lrow in enumerate(LIGHTNING_SHAPE):
                for lx, lch in enumerate(lrow):
                    if lch == '#':
                        painter.fillRect(int(lx_base + lx * l_cell), int(ly_base + ly * l_cell), l_cell, l_cell, l_color)
        elif self.lightning_particle and self.lightning_particle.opacity > 0:
            l_color = QColor(self.lightning_particle.color)
            l_color.setAlphaF(self.lightning_particle.opacity)
            l_cell = 4
            for ly, lrow in enumerate(LIGHTNING_SHAPE):
                for lx, lch in enumerate(lrow):
                    if lch == '#':
                        px = int(self.lightning_particle.x + lx * l_cell)
                        py = int(self.lightning_particle.y + ly * l_cell)
                        painter.fillRect(px, py, l_cell, l_cell, l_color)

        # Draw offline '?' + flickering Wi-Fi symbol above creature, or rebuilding arcs on reconnect
        if self.state == State.OFFLINE:
            q_color = QColor(PALETTE['offline'])
            q_cell = self.prop_cell
            bob_y = math.sin(self.offline_phase) * 3.0
            wx_base, wy_base = self.prop_position(WIFI_SHAPE, 'above')
            for wy, wrow in enumerate(WIFI_SHAPE):
                if wy < len(self.wifi_flicker) and not self.wifi_flicker[wy]:
                    continue
                for wx, wch in enumerate(wrow):
                    if wch == '#':
                        painter.fillRect(int(wx_base + wx * q_cell), int(wy_base + bob_y + wy * q_cell), q_cell, q_cell, q_color)
            qx_base, qy_base = self.prop_position(QUESTION_SHAPE, 'right')
            for qy, qrow in enumerate(QUESTION_SHAPE):
                for qx, qch in enumerate(qrow):
                    if qch == '#':
                        painter.fillRect(int(qx_base + qx * q_cell), int(qy_base + bob_y + qy * q_cell), q_cell, q_cell, q_color)
        elif self.wifi_rebuild_timer > 0.0:
            w_color = QColor(PALETTE['walk'])
            w_cell = self.prop_cell
            wx_base, wy_base = self.prop_position(WIFI_SHAPE, 'above')
            visible_rows = min(5, int((0.75 - self.wifi_rebuild_timer) / 0.15) + 1)
            for wy, wrow in enumerate(WIFI_SHAPE):
                if wy < 5 - visible_rows:
                    continue
                for wx, wch in enumerate(wrow):
                    if wch == '#':
                        painter.fillRect(int(wx_base + wx * w_cell), int(wy_base + wy * w_cell), w_cell, w_cell, w_color)

        # Draw shedding red cubes / purple dissolve particles
        for sp in self.shed_particles:
            if sp.opacity > 0:
                sp_color = QColor(sp.color)
                sp_color.setAlphaF(sp.opacity)
                painter.fillRect(int(sp.x), int(sp.y), 6, 6, sp_color)

        # Draw confetti / water splash particles
        for cp in self.confetti_particles:
            if cp.opacity > 0:
                cp_color = QColor(cp.color)
                cp_color.setAlphaF(cp.opacity)
                painter.fillRect(int(cp.x), int(cp.y), 5, 5, cp_color)

        # Draw floating overlay props (parcel, USB connector)
        for prop in self.overlay_props:
            if prop.opacity > 0:
                p_color = QColor(prop.color)
                p_color.setAlphaF(prop.opacity)
                for py, prow in enumerate(prop.shape):
                    for px, pch in enumerate(prow):
                        if pch == '#':
                            painter.fillRect(
                                int(prop.x + px * prop.cell_size),
                                int(prop.y + py * prop.cell_size),
                                prop.cell_size,
                                prop.cell_size,
                                p_color
                            )

        # Draw active reminder prop (water drop or eye)
        if self.state == State.REMINDER:
            r_type = self.state_context.get('reminder')
            shape = WATER_SHAPE if r_type == 'water' else (EYE_SHAPE if r_type == 'eyes' else None)
            if shape:
                r_color = QColor(PALETTE.get(r_type, PALETTE['walk']))
                r_cell = self.prop_cell
                rx_base, ry_base = self.prop_position(shape, 'above')
                for ry, rrow in enumerate(shape):
                    for rx, rch in enumerate(rrow):
                        if rch == '#':
                            painter.fillRect(
                                int(rx_base + rx * r_cell),
                                int(ry_base + ry * r_cell),
                                r_cell,
                                r_cell,
                                r_color
                            )

        # WP14: 10 orbiting pet-sized cubes above the head (1 vanishes per 10%)
        if self.focus_timer.running or (0 < self.focus_timer.seconds_left() < self.focus_timer.total_duration):
            n = ring_count(self.focus_timer.progress(), 10)
            ring_color = QColor(PALETTE['focus'] if self.focus_timer.mode == 'focus' else PALETTE['focus_break_color'])
            cx = self.offset_x + 4.5 * self.pet_size
            cy = self.offset_y - 2 * self.pet_size
            for rx, ry in ring_positions(n, self.ring_phase, cx, cy, 6 * self.pet_size, 1.6 * self.pet_size):
                painter.fillRect(int(rx), int(ry), self.pet_layout.cube, self.pet_layout.cube, ring_color)

        # Draw late-night indigo moon & falling stars after midnight
        if is_late_night(datetime.now().hour) and self.state != State.SLEEP:
            m_color = QColor(PALETTE['night'])
            m_cell = self.prop_cell
            moon_x, moon_y = self.prop_position(MOON_SHAPE)
            for my, mrow in enumerate(MOON_SHAPE):
                for mx, mch in enumerate(mrow):
                    if mch == '#':
                        painter.fillRect(int(moon_x + mx * m_cell), int(moon_y + my * m_cell), m_cell, m_cell, m_color)
            for fs in self.falling_stars:
                if fs.opacity > 0:
                    fs_color = QColor(fs.color)
                    fs_color.setAlphaF(fs.opacity)
                    painter.fillRect(int(fs.x), int(fs.y), 4, 4, fs_color)

        # Draw deadline sign (orange -> red, faster pulse as due approaches)
        if self.deadlines:
            try:
                status_label, d_color_hex, d_days = min(
                    (deadline_status(d) for d in self.deadlines),
                    key=lambda item: item[2]
                )
                if d_days <= 7:
                    pulse_speed = 1.8 if d_days <= 0 else (1.0 if d_days <= 3 else 0.5)
                    alpha = 0.6 + 0.4 * abs(math.sin(self.flash_phase * pulse_speed))
                    d_color = QColor(d_color_hex)
                    d_color.setAlphaF(alpha)
                    d_cell = self.prop_cell
                    d_rows = sign_rows(d_days)
                    dx_base, dy_base = self.prop_position(d_rows, 'above')
                    for dy, drow in enumerate(d_rows):
                        for dx, dch in enumerate(drow):
                            if dch == '#':
                                painter.fillRect(int(dx_base + dx * d_cell), int(dy_base + dy * d_cell), d_cell, d_cell, d_color)
            except ValueError:
                pass

        # Draw RAM burden parcel box above the head
        if self.is_ram_burden and self.state not in (State.HIDDEN, State.SLEEP, State.DND):
            ram_color = QColor(PALETTE['ram'])
            ram_cell = self.prop_cell
            rx_base, ry_base = self.prop_position(PARCEL_SHAPE, 'above')
            for ry, rrow in enumerate(PARCEL_SHAPE):
                for rx, rch in enumerate(rrow):
                    if rch == '#':
                        painter.fillRect(int(rx_base + rx * ram_cell), int(ry_base + ry * ram_cell), ram_cell, ram_cell, ram_color)

        # Draw DND cube moon beside the gray pet
        if self.state == State.DND:
            m_color = QColor(PALETTE['night'])
            m_cell = self.prop_cell
            mx_base, my_base = self.prop_position(MOON_SHAPE, 'right')
            for my, mrow in enumerate(MOON_SHAPE):
                for mx, mch in enumerate(mrow):
                    if mch == '#':
                        painter.fillRect(int(mx_base + mx * m_cell), int(my_base + my * m_cell), m_cell, m_cell, m_color)

        # Draw active foreground app prop (laptop + typing hands, orbiting globe, headphones)
        if self.active_app_prop and self.state not in (State.HIDDEN, State.DND, State.SLEEP, State.OFFLINE, State.REMINDER):
            prop_map = {
                'laptop': (LAPTOP_SHAPE, PALETTE['app_laptop']),
                'globe': (GLOBE_SHAPE, PALETTE['app_globe']),
                'headphones': (HEADPHONES_SHAPE, PALETTE['app_headphones']),
            }
            if self.active_app_prop in prop_map:
                a_shape, a_hex = prop_map[self.active_app_prop]
                a_color = QColor(a_hex)
                a_cell = self.prop_cell
                ax_base, ay_base = self.prop_position(a_shape, 'left')
                if self.active_app_prop == 'globe':
                    ax_base += math.cos(self.ring_phase) * self.pet_size * 0.6
                    ay_base += math.sin(self.ring_phase) * self.pet_size * 0.35
                for ay, arow in enumerate(a_shape):
                    for ax, ach in enumerate(arow):
                        if ach == '#':
                            painter.fillRect(int(ax_base + ax * a_cell), int(ay_base + ay * a_cell), a_cell, a_cell, a_color)
                if self.active_app_prop == 'laptop':
                    hand_y = ay_base + len(a_shape) * a_cell + 1
                    off_l = int(2 * abs(math.sin(self.offline_phase * 3.0)))
                    off_r = int(2 * abs(math.cos(self.offline_phase * 3.0)))
                    painter.fillRect(int(ax_base + a_cell), int(hand_y - off_l), a_cell, a_cell, a_color)
                    painter.fillRect(int(ax_base + 4 * a_cell), int(hand_y - off_r), a_cell, a_cell, a_color)

        # Draw each particle cube
        cube_size = self.pet_layout.cube
        offset_x = self.offset_x
        offset_y = self.offset_y
        for c in self.cubes:
            if c.alpha <= 0.02:
                continue
            if self.is_dragging:
                color = QColor(PALETTE['drag'])
            else:
                color = QColor(c.color)
            color.setAlphaF(max(0.0, min(1.0, c.alpha)))

            if c.kind in ('eye', 'lid'):
                x, y = int(c.x) + offset_x, int(c.y) + offset_y
                palette = kind_colors(c.color)
                if c.kind == 'lid' or self.state == State.SLEEP or self.blink_remaining > 0:
                    painter.fillRect(x, y + cube_size // 3, cube_size, max(1, cube_size // 3), QColor(palette['lid']))
                else:
                    h = max(1, round(cube_size * 0.6)) if is_late_night(datetime.now().hour) else cube_size
                    painter.fillRect(x, y, cube_size, h, QColor(PALETTE['white']))
                    pupil = max(1, round(h * 0.45))
                    dx = round((cube_size - pupil) * (0.5 + self.look_direction * 0.25))
                    painter.fillRect(x + dx, y + (h - pupil) // 2, pupil, pupil, QColor(palette['pupil']))
                continue
            painter.fillRect(
                int(c.x) + offset_x,
                int(c.y) + offset_y,
                cube_size,
                cube_size,
                color
            )

        for food in self.food_cubes:
            painter.fillRect(int(offset_x + food.x), int(offset_y + food.y),
                             self.prop_cell, self.prop_cell, QColor(food.color))

        # Happy mood gets brief procedural cube sparkles.
        if self.mood >= 75 and self.state not in (State.DND, State.HIDDEN, State.SLEEP):
            sparkle_color = QColor(PALETTE['sparkle'])
            sparkle_phase = self.music_phase * 1.7
            for i, (sx, sy) in enumerate(((2, -1), (7, -2), (10, 1), (-1, 2))):
                if math.sin(sparkle_phase + i * 1.8) > 0.45:
                    sparkle_color.setAlpha(max(40, min(255, int(80 + self.mood * 1.75))))
                    painter.fillRect(int(self.offset_x + sx * self.pet_size), int(self.offset_y + sy * self.pet_size), 3, 3, sparkle_color)

        if self.yawn_remaining > 0 and self.state != State.SLEEP:
            x, y = self.pet_layout.px(4, 5)
            painter.fillRect(x, y, cube_size, max(1, int(cube_size * 0.8)), QColor('#04342c'))

        if self.speech_bubble and self.speech_bubble.visible_text:
            self.draw_speech_bubble(painter, self.speech_bubble.visible_text)

        # Keep the heart burst above speech bubbles so the interaction stays visible.
        for heart in self.hearts:
            if heart.opacity <= 0:
                continue
            heart_color = QColor(PALETTE['click'])
            heart_color.setAlphaF(heart.opacity)
            cell_size = heart.cell_size
            for hy, hrow in enumerate(HEART_SHAPE):
                for hx, hch in enumerate(hrow):
                    if hch == '#':
                        painter.fillRect(
                            int(heart.x + hx * cell_size),
                            int(heart.y + hy * cell_size),
                            cell_size,
                            cell_size,
                            heart_color,
                        )

    def closeEvent(self, event):
        try:
            self.save_current_settings()
        except OSError:
            pass
        if hasattr(self, 'network_monitor') and self.network_monitor:
            self.network_monitor.stop()
        if hasattr(self, 'download_watcher') and self.download_watcher:
            self.download_watcher.stop()
        if hasattr(self, 'typing_monitor') and self.typing_monitor:
            self.typing_monitor.stop()
        if hasattr(self, 'audio_monitor') and self.audio_monitor:
            self.audio_monitor.stop()
        super().closeEvent(event)

    def draw_speech_bubble(self, painter: QPainter, text: str):
        """Draw a pixel-border bubble sized to its rendered, wrapped text."""
        metrics = QFontMetrics(painter.font())
        max_width = max(40, self.width() - 4)
        max_text_width = max(24, max_width - 16)
        words = str(text).split()
        lines = []
        current = ''
        for word in words:
            candidate = f'{current} {word}'.strip()
            if current and metrics.horizontalAdvance(candidate) <= max_text_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = ''
            # Also break unusually long words so no glyph can exceed the bubble.
            for char in word:
                if current and metrics.horizontalAdvance(current + char) > max_text_width:
                    lines.append(current)
                    current = char
                else:
                    current += char
        if current or not lines:
            lines.append(current)

        line_height = max(12, metrics.height())
        text_width = max(metrics.horizontalAdvance(line) for line in lines)
        width = min(max_width, max(40, int(text_width + 16)))
        height = len(lines) * line_height + 12
        x = max(2, min((self.width() - width) // 2, self.width() - width - 2))
        y = max(2, self.offset_y - height - 2 * self.pet_size)
        edge = QColor(PALETTE['white'])
        fill = QColor(PALETTE['tray_background'])
        painter.fillRect(x + 4, y, width - 8, height, fill)
        painter.fillRect(x, y + 4, width, height - 8, fill)
        for xx in range(x + 4, x + width - 4, 4):
            painter.fillRect(xx, y, 3, 3, edge)
            painter.fillRect(xx, y + height - 3, 3, 3, edge)
        for yy in range(y + 4, y + height - 4, 4):
            painter.fillRect(x, yy, 3, 3, edge)
            painter.fillRect(x + width - 3, yy, 3, 3, edge)
        painter.fillRect(x + 3, y + 3, 3, 3, edge)
        painter.fillRect(x + width - 6, y + 3, 3, 3, edge)
        painter.fillRect(x + 3, y + height - 6, 3, 3, edge)
        painter.fillRect(x + width - 6, y + height - 6, 3, 3, edge)
        painter.setPen(QColor(PALETTE['white']))
        for index, line in enumerate(lines):
            painter.drawText(x + 8, y + 6 + metrics.ascent() + index * line_height, line)
