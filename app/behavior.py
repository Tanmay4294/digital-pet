# app/behavior.py
"""Autonomous idle/walk alternation and active-time reminders. No Qt imports."""
import random
import time


class WalkPlanner:
    """Walk 4-9 s, then stand idle 3-6 s (blinking and looking around), then repeat."""

    def __init__(self, rng=random.uniform, clock=time.monotonic):
        self.rng, self.clock = rng, clock
        self.walking = True
        self.until = clock() + rng(4, 9)

    def update(self):
        now = self.clock()
        if now >= self.until:
            self.walking = not self.walking
            # Keep walks at the full designed duration and standing pauses at
            # the shortest designed duration so movement remains noticeable.
            self.until = now + (9.0 if self.walking else 3.0)
        return self.walking

    def resume_walking(self):
        """End a paused idle interval and resume the normal walk/idle cycle."""
        now = self.clock()
        self.walking = True
        self.until = now + 9.0


class ActiveReminders:
    """Break (2 h), water (45 min), eyes (30 min), counted in ACTIVE time at the PC.
    Away for 5+ minutes counts as a real break and resets the break clock.
    Nothing counts while away (idle >= 60 s) or while suppressed (DND/fullscreen/focus)."""

    def __init__(self, intervals=None):
        self.interval = intervals or {'break': 7200.0, 'water': 2700.0, 'eyes': 1800.0}
        self.used = {k: 0.0 for k in self.interval}

    def tick(self, dt, idle_seconds, suppressed=False):
        if idle_seconds >= 300:
            self.used['break'] = 0.0
        if suppressed or idle_seconds >= 60:
            return []
        due = []
        for key in self.used:
            self.used[key] += dt
            if self.used[key] >= self.interval[key]:
                self.used[key] = 0.0
                due.append(key)
        return due
