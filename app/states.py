from enum import Enum, auto
from typing import Dict, Any

class State(Enum):
    HIDDEN = auto()
    DND = auto()
    CRITICAL_BATTERY = auto()
    CPU_PANIC = auto()
    CHARGING = auto()
    OFFLINE = auto()
    REMINDER = auto()
    MUSIC = auto()
    TYPING = auto()
    SLEEP = auto()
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
        'music': False,
        'typing_rate': 0.0,
        'idle_seconds': 0.0,
        'walking': True,
    }

def resolve(s: Dict[str, Any]) -> State:
    """
    Central state resolver implementing strict priority hierarchy:
    Fullscreen Hide > DND > Critical Battery > CPU Panic > Charging >
    Offline > Reminders > Music > Typing > Sleep > Walk / Idle.
    """
    if s.get('fullscreen'):
        return State.HIDDEN
    if s.get('dnd'):
        return State.DND
    battery = s.get('battery')
    plugged = s.get('plugged', False)
    if battery is not None and battery < 5 and not plugged:
        return State.CRITICAL_BATTERY
    if s.get('cpu_panic') or s.get('cpu', 0.0) >= 90:
        return State.CPU_PANIC
    if plugged:
        return State.CHARGING
    if not s.get('online', True):
        return State.OFFLINE
    if s.get('reminder'):
        return State.REMINDER
    if s.get('music'):
        return State.MUSIC
    if s.get('typing_rate', 0.0) > 3:
        return State.TYPING
    if s.get('idle_seconds', 0.0) >= 300:
        return State.SLEEP
    return State.WALK if s.get('walking', False) else State.IDLE
