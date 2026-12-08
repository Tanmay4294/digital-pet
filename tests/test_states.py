import pytest
from app.states import State, resolve, default_state_context


def test_default_state():
    ctx = default_state_context()
    assert resolve(ctx) == State.WALK
    ctx['walking'] = False
    assert resolve(ctx) == State.IDLE


def test_priority_fullscreen_overrides_everything():
    ctx = default_state_context()
    ctx.update({
        'fullscreen': True,
        'dnd': True,
        'battery': 2,
        'plugged': False,
        'cpu': 99.0,
        'online': False,
        'reminder': 'water',
        'focus': True,
        'music': True,
        'typing_rate': 10.0,
        'idle_seconds': 500,
    })
    assert resolve(ctx) == State.HIDDEN


def test_priority_dnd_overrides_battery_and_panics():
    ctx = default_state_context()
    ctx.update({
        'fullscreen': False,
        'dnd': True,
        'battery': 3,
        'plugged': False,
        'cpu': 95.0,
        'reminder': 'break',
    })
    assert resolve(ctx) == State.DND


def test_priority_critical_battery():
    ctx = default_state_context()
    ctx.update({
        'battery': 4,
        'plugged': False,
        'cpu': 95.0,
        'online': False,
    })
    assert resolve(ctx) == State.CRITICAL_BATTERY

    # If plugged, not critical battery
    ctx['plugged'] = True
    assert resolve(ctx) != State.CRITICAL_BATTERY


def test_priority_cpu_panic_over_low_battery_and_charging():
    ctx = default_state_context()
    ctx.update({
        'cpu': 90.0,
        'battery': 15,
        'plugged': True,
        'online': False,
    })
    assert resolve(ctx) == State.CPU_PANIC

    ctx['cpu'] = 89.9
    assert resolve(ctx) == State.CHARGING


def test_priority_low_battery():
    ctx = default_state_context()
    ctx.update({
        'battery': 15,
        'plugged': False,
        'online': False,
        'reminder': 'water',
    })
    assert resolve(ctx) == State.LOW_BATTERY

    # Plugged at 15% -> CHARGING
    ctx['plugged'] = True
    assert resolve(ctx) == State.CHARGING


def test_priority_charging_over_offline():
    ctx = default_state_context()
    ctx.update({
        'plugged': True,
        'online': False,
        'reminder': 'water',
    })
    assert resolve(ctx) == State.CHARGING


def test_priority_offline_over_reminders():
    ctx = default_state_context()
    ctx.update({
        'plugged': False,
        'online': False,
        'reminder': 'water',
        'music': True,
    })
    assert resolve(ctx) == State.OFFLINE


def test_priority_reminder_over_sleep_and_music():
    ctx = default_state_context()
    ctx.update({
        'reminder': 'break',
        'idle_seconds': 400,
        'focus': True,
        'music': True,
        'typing_rate': 12.0,
    })
    assert resolve(ctx) == State.REMINDER


def test_priority_sleep_beats_pomodoro_music_and_typing():
    ctx = default_state_context()
    ctx.update({
        'idle_seconds': 300,
        'focus': True,
        'music': True,
        'typing_rate': 8.0,
    })
    assert resolve(ctx) == State.SLEEP

    ctx['idle_seconds'] = 299
    assert resolve(ctx) == State.POMODORO


def test_priority_pomodoro_over_music_and_typing():
    ctx = default_state_context()
    ctx.update({
        'focus': True,
        'music': True,
        'typing_rate': 8.0,
    })
    assert resolve(ctx) == State.POMODORO


def test_priority_music_over_typing():
    ctx = default_state_context()
    ctx.update({
        'music': True,
        'typing_rate': 8.0,
    })
    assert resolve(ctx) == State.MUSIC


def test_no_battery_hardware_defaults_to_walk():
    ctx = default_state_context()
    ctx['battery'] = None
    ctx['plugged'] = False
    assert resolve(ctx) == State.WALK


def test_music_takes_priority_over_charging_but_keeps_critical_suppression():
    ctx = default_state_context()
    ctx.update({'plugged': True, 'music': True})
    assert resolve(ctx) == State.MUSIC

    ctx.update({'battery': 4, 'plugged': False})
    assert resolve(ctx) == State.CRITICAL_BATTERY

    ctx.update({'battery': 50, 'plugged': True, 'cpu': 95})
    assert resolve(ctx) == State.CPU_PANIC

    ctx.update({'cpu': 0, 'typing_rate': 8, 'music': False})
    assert resolve(ctx) == State.TYPING
