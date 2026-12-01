import time
from typing import Dict, List, Optional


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
