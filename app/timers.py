import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from app.animation import PALETTE


class Reminders:
    """
    Monotonic health reminder scheduler for break (2h), water (45m), and eye rest (30m).
    Pauses/reschedules while suppressed (DND, fullscreen, or focus mode) to avoid nagging.
    """
    def __init__(self, intervals: Optional[Dict[str, float]] = None, clock_fn=time.monotonic):
        self.clock_fn = clock_fn
        now = self.clock_fn()
        self.interval: Dict[str, float] = dict(intervals) if intervals else {
            'break': 7200.0,
            'water': 2700.0,
            'eyes': 1800.0,
        }
        self.last: Dict[str, float] = {k: now for k in self.interval}
        self._suppressed_at: Optional[float] = None

    def due(self, suppressed: bool = False) -> List[str]:
        now = self.clock_fn()
        if suppressed:
            if self._suppressed_at is None:
                self._suppressed_at = now
            return []

        # If resuming from suppression, shift last timestamps forward by suppressed duration
        # so reminders do not fire all at once when DND/fullscreen ends.
        if self._suppressed_at is not None:
            paused_duration = max(0.0, now - self._suppressed_at)
            for k in self.last:
                self.last[k] += paused_duration
            self._suppressed_at = None

        due_list = [
            k for k in self.last
            if now - self.last[k] >= self.interval[k]
        ]
        for k in due_list:
            self.last[k] = now
        return due_list


class FocusTimer:
    """
    Monotonic Pomodoro timer supporting 25-minute focus, configurable short break,
    pause/resume, and completion detection without blocking on sleep().
    """
    def __init__(self, focus_minutes: float = 25.0, break_minutes: float = 5.0, clock_fn=time.monotonic):
        self.clock_fn = clock_fn
        self.focus_duration = focus_minutes * 60.0
        self.break_duration = break_minutes * 60.0
        self.mode: str = 'focus'
        self.end: Optional[float] = None
        self.remaining: float = self.focus_duration
        self._completed_fired: bool = False

    @property
    def running(self) -> bool:
        return self.end is not None

    @property
    def total_duration(self) -> float:
        return self.focus_duration if self.mode == 'focus' else self.break_duration

    def start(self):
        if self.remaining <= 0:
            self.remaining = self.total_duration
            self._completed_fired = False
        self.end = self.clock_fn() + self.remaining

    def pause(self):
        if self.end is not None:
            self.remaining = max(0.0, self.end - self.clock_fn())
            self.end = None

    def resume(self):
        if self.end is None and self.remaining > 0:
            self.start()

    def reset(self, mode: str = 'focus'):
        self.mode = mode
        self.end = None
        self.remaining = self.total_duration
        self._completed_fired = False

    def start_break(self):
        self.reset('break')
        self.start()

    def seconds_left(self) -> float:
        if self.end is not None:
            return max(0.0, self.end - self.clock_fn())
        return max(0.0, self.remaining)

    def progress(self) -> float:
        """Returns fraction of time remaining in [0.0, 1.0]."""
        total = self.total_duration
        if total <= 0:
            return 0.0
        return max(0.0, min(1.0, self.seconds_left() / total))

    def check_completed(self) -> Optional[str]:
        """
        Returns the completed mode ('focus' or 'break') once when timer hits 0,
        then stops the timer cleanly.
        """
        if self.end is not None and not self._completed_fired:
            if self.clock_fn() >= self.end:
                self.remaining = 0.0
                self.end = None
                self._completed_fired = True
                return self.mode
        return None


def deadline_days(iso_date: str, now_dt: Optional[datetime] = None) -> int:
    """
    Parses an ISO datetime/date string and returns integer days remaining
    relative to the local timezone date (negative = past due, 0 = today, >0 = upcoming).
    """
    parsed = datetime.fromisoformat(iso_date)
    if parsed.tzinfo is not None:
        target = parsed.astimezone().date()
    else:
        target = parsed.date()
    today = (now_dt or datetime.now()).date()
    return (target - today).days


def deadline_status(iso_date: str, now_dt: Optional[datetime] = None) -> Tuple[str, str, int]:
    """
    Returns (status_label, hex_color, days_left) for a deadline.
    Orange -> Red gradient based on urgency.
    """
    days = deadline_days(iso_date, now_dt=now_dt)
    if days < 0:
        return ('past_due', PALETTE['cpu_panic'], days)
    if days == 0:
        return ('today', PALETTE['cpu_panic'], 0)
    if days <= 3:
        return ('soon', PALETTE['deadline_urgent'], days)
    return ('upcoming', PALETTE['deadline_upcoming'], days)


def time_palette(hour: int) -> str:
    """
    Returns the circadian base hex color for the given local hour (0..23).
    """
    if 6 <= hour < 12:
        return PALETTE['morning']
    if 12 <= hour < 18:
        return PALETTE['walk']
    if 18 <= hour < 22:
        return PALETTE['evening']
    return PALETTE['night_deep']


def is_late_night(hour: int) -> bool:
    """Returns True after midnight (00:00 - 04:59) for indigo moon & falling stars."""
    return 0 <= hour < 5


def time_speed_factor(hour: int) -> float:
    """Returns circadian speed multiplier: morning 1.15, afternoon 1.0, evening 0.9, night 0.7."""
    if 6 <= hour < 12:
        return 1.15
    if 12 <= hour < 18:
        return 1.0
    if 18 <= hour < 22:
        return 0.9
    return 0.7


def greeting(hour: int) -> str:
    """Returns time-aware startup greeting."""
    if 5 <= hour < 12:
        return 'Good morning!'
    if 12 <= hour < 17:
        return 'Good afternoon!'
    if 17 <= hour < 22:
        return 'Good evening!'
    return 'Working late?'
