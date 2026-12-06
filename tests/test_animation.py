import pytest
from app.cubes import Cube
from app.animation import spring, apply_squash, apply_jump, set_cubes_color, PALETTE, EFFECTS, apply_effect, effect_state, apply_idle_face, SpeechBubble, apply_equalizer_dance

def test_spring_convergence():
    c = Cube(home_x=0.0, home_y=0.0, x=0.0, y=0.0)
    target_x, target_y = 50.0, 50.0
    
    # Simulate multiple small timesteps
    dt = 0.016
    for _ in range(60):
        spring(c, target_x, target_y, dt)
        
    # After ~1 second, cube should be close to target
    assert abs(c.x - target_x) < 2.0
    assert abs(c.y - target_y) < 2.0

def test_spring_dt_clamping():
    c = Cube(home_x=0.0, home_y=0.0, x=0.0, y=0.0)
    # Huge dt (e.g. 1.0s system freeze) should be clamped to 0.04 to prevent explosion
    spring(c, 100.0, 100.0, dt=1.0)
    assert not (c.x > 500.0 or c.y > 500.0)
    assert not (c.vx > 5000.0 or c.vy > 5000.0)


def test_equalizer_bounce_grows_with_audio_level():
    quiet = Cube(0.0, 0.0, 0.0, 0.0)
    loud = Cube(0.0, 0.0, 0.0, 0.0)
    apply_equalizer_dance([quiet], phase=1.5708, intensity=0.0, dt=0.016)
    apply_equalizer_dance([loud], phase=1.5708, intensity=1.0, dt=0.016)
    assert abs(loud.y) > abs(quiet.y)
    assert loud.color == quiet.color


def test_equalizer_stretches_columns_into_audio_bars():
    quiet_top = Cube(0.0, 0.0, 0.0, 0.0)
    quiet_bottom = Cube(0.0, 54.0, 0.0, 54.0)
    loud_top = Cube(0.0, 0.0, 0.0, 0.0)
    loud_bottom = Cube(0.0, 54.0, 0.0, 54.0)
    apply_equalizer_dance([quiet_top, quiet_bottom], phase=1.2, intensity=0.0, dt=0.016)
    apply_equalizer_dance([loud_top, loud_bottom], phase=1.2, intensity=1.0, dt=0.016)
    assert loud_top.y < quiet_top.y
    assert loud_bottom.y > quiet_bottom.y

def test_apply_squash_and_jump():
    cubes = [Cube(home_x=0.0, home_y=0.0, x=0.0, y=0.0, vy=0.0)]
    apply_squash(cubes, impulse_y=60.0)
    assert cubes[0].vy == 60.0

    apply_jump(cubes, impulse_y=-100.0)
    assert cubes[0].vy == -40.0

def test_set_cubes_color():
    cubes = [Cube(home_x=0.0, home_y=0.0, x=0.0, y=0.0, color='#000000') for _ in range(3)]
    set_cubes_color(cubes, PALETTE['click'])
    for c in cubes:
        assert c.color == PALETTE['click']

def test_all_named_effects_are_dispatchable():
    for name in EFFECTS:
        cubes = [Cube(0.0, 0.0, 0.0, 0.0), Cube(9.0, 9.0, 9.0, 9.0)]
        apply_effect(name, cubes, phase=0.5, intensity=2.0, dt=0.016)
        assert len(cubes) == 2
    from app.animation import PROPS
    assert len(PROPS) == 15

def test_effect_dispatch_rejects_unknown_name():
    with pytest.raises(ValueError):
        apply_effect('unknown', [])

def test_effect_state_is_composable():
    cubes = [Cube(0.0, 0.0, 0.0, 0.0)]
    callback = effect_state('burst', cubes, intensity=2.0)
    callback()
    assert cubes[0].vx == 0.0  # One cube is its own center; callback ran safely.

def test_idle_face_applies_subtle_bob_and_look():
    cubes = [Cube(30.0, 30.0, 30.0, 30.0)]
    apply_idle_face(cubes, phase=1.0, look_direction=1, dt=0.016)
    assert cubes[0].x > 30.0
    assert cubes[0].y > 30.0

def test_speech_bubble_reveals_text_over_time():
    bubble = SpeechBubble('Hello', lifetime=3.0, chars_per_second=2.0)
    assert bubble.visible_text == 'H'
    bubble.update(1.5)
    assert bubble.visible_text == 'Hel'
    assert bubble.update(0.5)
    assert bubble.visible_text == 'Hell'
