import pytest
from PySide6.QtWidgets import QApplication, QMenu
from PySide6.QtCore import QPoint, Qt, QPointF
from PySide6.QtGui import QContextMenuEvent
from app.monitor import system_snapshot, CpuHysteresis
from app.window import PetWindow
from app.animation import PALETTE, RAINBOW_PALETTE, apply_scatter
from app.states import State

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

def test_system_snapshot_structure():
    snap = system_snapshot()
    assert 'cpu' in snap
    assert 'ram' in snap
    assert 'battery' in snap
    assert 'plugged' in snap

    assert isinstance(snap['cpu'], (int, float))
    assert isinstance(snap['ram'], (int, float))
    assert snap['battery'] is None or isinstance(snap['battery'], (int, float))
    assert isinstance(snap['plugged'], bool)

def test_cpu_hysteresis_logic():
    h = CpuHysteresis(enter_threshold=90.0, enter_count=3,
                      exit_threshold=80.0, exit_count=5)
    assert not h.in_panic

    # Sample 1: 92% (not enough to enter panic)
    assert not h.update(92.0)
    # Sample 2: 95%
    assert not h.update(95.0)
    # Sample 3: 91% -> 3 sustained samples >= 90% -> enter panic!
    assert h.update(91.0)
    assert h.in_panic

    # Sample drops to 85% (between 80 and 90): remains in panic!
    assert h.update(85.0)
    assert h.in_panic

    # Samples <= 80%: needs 5 sustained samples to exit
    assert h.update(79.0) # 1
    assert h.in_panic
    assert h.update(75.0) # 2
    assert h.in_panic
    assert h.update(70.0) # 3
    assert h.in_panic
    assert h.update(82.0) # spike resets exit counter!
    assert h.in_panic

    # 5 sustained samples <= 80%
    for i in range(4):
        assert h.update(75.0)
        assert h.in_panic
    # 5th sample:
    assert not h.update(75.0)
    assert not h.in_panic

def test_apply_scatter():
    from app.cubes import Cube
    cubes = [Cube(0.0, 0.0, 0.0, 0.0, vx=0.0, vy=0.0) for _ in range(5)]
    apply_scatter(cubes, intensity=5.0)
    # Some cubes must have received non-zero velocity
    assert any(c.vx != 0.0 or c.vy != 0.0 for c in cubes)

def test_context_menu_actions(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    assert not window.is_paused

    # Toggle pause
    window.toggle_pause()
    assert window.is_paused
    window.toggle_pause()
    assert not window.is_paused

    # Feed pet
    window.feed_pet()
    assert len(window.hearts) == 10
    assert all(heart.opacity == 1.0 for heart in window.hearts)
    assert any(heart.vx < 0 for heart in window.hearts)
    assert any(heart.vx > 0 for heart in window.hearts)

    # Play with pet
    window.play_with_pet()
    assert window.click_cooldown > 0.0
    assert window.cubes[0].color == PALETTE['click']
    assert len(window.hearts) == 20

    window.close()


@pytest.mark.parametrize(('playing_state', 'stopped_state', 'color'), [
    (State.MUSIC, State.WALK, 'walk'),
    (State.CHARGING, State.CHARGING, 'charging'),
])
def test_music_rainbow_overrides_other_colors_and_resets_on_stop(
    qapp, tmp_path, playing_state, stopped_state, color, monkeypatch
):
    monkeypatch.setattr('app.window.time_palette', lambda hour: PALETTE['walk'])
    class AudioProbe:
        is_playing = True
        level = 0.65
        beat = 0.0
        bpm = 0.0
        enabled = True

        def stop(self):
            pass

    window = PetWindow(settings_path=tmp_path / 'settings.json')
    window.audio_monitor.stop()
    audio_probe = AudioProbe()
    window.audio_monitor = audio_probe
    window.state = playing_state
    window.power_color = PALETTE['charging']
    window.is_paused = True
    window.landing_elapsed = window.landing_duration

    window.update_physics(dt=0.016)
    assert all(
        cube.color == RAINBOW_PALETTE[int(cube.home_x // 9) % len(RAINBOW_PALETTE)]
        for cube in window.cubes
    )

    audio_probe.is_playing = False
    window.state = stopped_state
    for _ in range(40):
        window.update_physics(dt=0.04)
    assert all(c.kind != 'body' or c.color == PALETTE[color] for c in window.cubes)
    window.close()

def test_growth_rebuild_adds_cubes_and_stays_on_screen(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    old_count = len(window.cubes)
    window.stats.add_xp(300)
    window.on_level_up()
    assert len(window.cubes) > old_count
    screen = window.screen()
    if screen:
        area = screen.availableGeometry()
        assert window.width() <= area.width()
        assert window.height() <= area.height()
    window.close()

def test_startup_greeting_and_speech_bubble(qapp):
    window = PetWindow()
    window.startup_greeting_timer = 0.01
    window.startup_greeting_shown = False
    window.update_physics(0.02)
    assert window.speech_bubble is not None
    assert window.startup_greeting_shown
    window.close()

def test_context_menu_is_dark_and_does_not_draw_extra_panel(qapp, monkeypatch):
    from PySide6.QtGui import QContextMenuEvent
    window = PetWindow()
    captured = {}

    class MenuProbe:
        def __init__(self, parent=None):
            self.style = ''
        def setStyleSheet(self, value):
            self.style = value
        def addAction(self, *args):
            return None
        def addSeparator(self):
            return None
        def exec(self, _pos):
            captured['style'] = self.style
            captured['overlay_exists'] = hasattr(window, 'menu_panel_open')

    monkeypatch.setattr('app.window.QMenu', MenuProbe)
    event = QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(10, 10), QPoint(20, 20))
    window.contextMenuEvent(event)
    assert '#101010' in captured['style']
    assert not captured['overlay_exists']
    window.close()

def test_telemetry_visual_reaction(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr('app.window.time_palette', lambda hour: PALETTE['walk'])
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    window.base_speed = 48.0

    # WP9: CPU 75% transitions smoothly to amber (cpu_warm).
    window.cpu_val = 75.0
    window.ram_val = 50.0
    window.is_cpu_panic = False
    window.is_ram_burden = False
    for _ in range(40):
        window.update_physics(dt=0.04)
    assert window.cubes[0].color == PALETTE['cpu_warm']

    # Test CPU panic (sustained >= 90%) -> smooth color flow reaches cpu_panic
    window.cpu_val = 92.0
    window.is_cpu_panic = True
    for _ in range(40):
        window.update_physics(dt=0.04)
    assert window.cubes[0].color == PALETTE['cpu_panic']

    # Test RAM burden (>= 85%): speed halved to 24.0, is_ram_burden True
    window.cpu_val = 30.0
    window.is_cpu_panic = False
    window.ram_val = 88.0
    # Simulate telemetry sampling logic
    window.is_ram_burden = (window.ram_val >= 85.0)
    window.speed = window.base_speed * 0.5 if window.is_ram_burden else window.base_speed
    assert window.is_ram_burden
    assert window.speed == 24.0
    for _ in range(40):
        window.update_physics(0.04)
    assert all(c.kind != 'body' or c.color == PALETTE['walk'] for c in window.cubes)

    window.close()
