# app/states.py
from enum import Enum, auto
from typing import Any, Dict


class State(Enum):
    HIDDEN = auto()
    DND = auto()
    CRITICAL_BATTERY = auto()
    CPU_PANIC = auto()
    LOW_BATTERY = auto()  # NEW: battery < 20 % and not plugged in
    CHARGING = auto()
    OFFLINE = auto()
    REMINDER = auto()
    SLEEP = auto()        # MOVED UP: away from the PC beats music / typing / focus
    POMODORO = auto()     # NEW: focus timer running
    MUSIC = auto()
    TYPING = auto()
    WALK = auto()
    IDLE = auto()


def default_state_context() -> Dict[str, Any]:
    """Returns a clean default state dictionary."""
    return {
        'fullscreen': False,
        'dnd': False,
        'battery': None,
        'plugged': False,
        'cpu': 0.0,
        'online': True,
        'reminder': None,
        'focus': False,
        'music': False,
        'typing_rate': 0.0,
        'idle_seconds': 0.0,
        'walking': True,
    }


def resolve(s: Dict[str, Any]) -> State:
    """Fullscreen > DND > critical battery > CPU panic > low battery >
    offline > reminder > sleep > pomodoro > music > typing > charging > walk / idle."""
    if s.get('fullscreen'):
        return State.HIDDEN
    if s.get('dnd'):
        return State.DND
    battery = s.get('battery')
    plugged = s.get('plugged', False)
    on_battery = battery is not None and not plugged
    if on_battery and battery < 5:
        return State.CRITICAL_BATTERY
    if s.get('cpu_panic') or s.get('cpu', 0.0) >= 90:
        return State.CPU_PANIC
    if on_battery and battery < 20:
        return State.LOW_BATTERY
    if plugged and not s.get('music') and s.get('typing_rate', 0.0) <= 3:
        return State.CHARGING
    if not s.get('online', True):
        return State.OFFLINE
    if s.get('reminder'):
        return State.REMINDER
    if s.get('idle_seconds', 0.0) >= 300:
        return State.SLEEP
    if s.get('focus'):
        return State.POMODORO
    if s.get('music'):
        return State.MUSIC
    if s.get('typing_rate', 0.0) > 3:
        return State.TYPING
    return State.WALK if s.get('walking', False) else State.IDLE
