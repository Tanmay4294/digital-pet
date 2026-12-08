import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QMouseEvent
from app.window import PetWindow, HeartParticle
from app.animation import PALETTE

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

def test_advance_walk_movement(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    initial_x = window.x()
    window.advance_walk(dt=0.1)
    # Window should have moved horizontally according to direction * speed * dt
    assert window.x() != initial_x
    assert window.walk_phase > 0.0
    window.close()

def test_boundary_reversal(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    screen = window.screen()
    if screen:
        area = screen.availableGeometry()
        # Position window at right boundary
        window.move(area.right() - window.width() + 2, window.y())
        window.direction = 1
        window.advance_walk(dt=0.1)
        # Should have reversed direction to -1
        assert window.direction == -1
    window.close()

def test_click_distinct_from_drag(qapp):
    window = PetWindow()
    
    # 1. Simulate a simple Click (movement < threshold)
    press_event = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(10, 10),
        QPointF(100, 100),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier
    )
    window.mousePressEvent(press_event)
    assert window.drag_origin is not None
    assert not window.is_dragging

    # Release without moving past threshold
    release_event = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease,
        QPointF(11, 10),
        QPointF(101, 100),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier
    )
    window.mouseReleaseEvent(release_event)
    
    # Click reaction triggers a pink heart burst and jump impulse.
    assert window.cubes[0].color == PALETTE['click']
    assert len(window.hearts) == 10
    assert all(heart.opacity == 1.0 for heart in window.hearts)
    assert window.click_cooldown > 0.0
    
    window.close()

def test_drag_and_landing_squash(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    for cube in window.cubes:
        cube.x = cube.home_x
        cube.y = cube.home_y
        cube.vx = cube.vy = 0.0
        cube.delay = 0.0
    
    # Press
    press_event = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(10, 10),
        QPointF(100, 100),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier
    )
    window.mousePressEvent(press_event)
    
    # Move beyond drag_threshold (e.g. 50px delta)
    move_event = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(60, 60),
        QPointF(150, 150),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier
    )
    window.mouseMoveEvent(move_event)
    
    assert window.is_dragging
    assert window.cubes[0].color == PALETTE['drag']
    window.is_ram_burden = True
    window.update_physics(dt=0.016)
    # Cubes on the trailing side lag behind the cursor under spring physics.
    assert window.cubes[0].x < window.cubes[0].home_x
    for _ in range(40):
        window.update_physics(dt=0.04)
    assert all(c.kind != 'body' or c.color == PALETTE['drag'] for c in window.cubes)
    
    # Release after drag: triggers landing squash bounce, resets color to walk
    release_event = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease,
        QPointF(60, 60),
        QPointF(150, 150),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier
    )
    window.mouseReleaseEvent(release_event)
    
    assert not window.is_dragging
    assert window.cubes[0].color == PALETTE['walk']
    # WP3: releasing above ground starts Gravity instead of squashing in mid-air
    if window.y() < window.ground_y():
        assert window.gravity is not None
        while window.gravity is not None:
            y, landed = window.gravity.step(0.04)
            window.move(window.x(), round(y))
            if landed:
                window.gravity = None
                window.landing_elapsed = 0.0
        window.update_physics(0.016)
    # Cube vertical velocity or position should reflect landing squash
    assert window.cubes[0].vy > 0 or window.cubes[0].y > window.cubes[0].home_y

    # The landing settle progresses from the top row toward the bottom row.
    for cube in window.cubes:
        cube.x = cube.home_x
        cube.y = cube.home_y
        cube.vx = cube.vy = 0.0
        cube.delay = 0.0
    window.landing_elapsed = 0.40
    window.update_physics(dt=0.016)
    top = min(window.cubes, key=lambda cube: cube.home_y)
    bottom = max(window.cubes, key=lambda cube: cube.home_y)
    assert abs(bottom.y - bottom.home_y) > abs(top.y - top.home_y)
    
    window.close()


@pytest.mark.parametrize('loss', ['closed', 'moved', 'replaced'])
def test_scaled_edge_walk_and_drop(qapp, monkeypatch, tmp_path, loss):
    from app.integrations import WindowEdge

    window = PetWindow(settings_path=tmp_path / 'settings.json')
    window.edge_anchor_enabled = True
    window.is_paused = True
    screen = window.screen()
    edge = WindowEdge(1, (150, 450, 900, 750), (0, 0, 1200, 900), screen.name())
    monkeypatch.setattr('app.window.foreground_edge', lambda: edge)
    monkeypatch.setattr(window, 'devicePixelRatioF', lambda: 1.5)
    window.poll_edge_anchor()
    assert window.anchor_target.y() + window.pet_layout.feet_bottom == screen.geometry().top() + 300
    window.advance_edge_anchor(10)
    start = window.pos()
    window.advance_edge_anchor(1)
    assert window.pos() == start
    window.is_paused = False
    window.direction = 1
    window.advance_edge_anchor(20)
    assert window.x() == window.edge_limits[1]
    window.poll_edge_anchor()
    window.advance_edge_anchor(20)
    assert window.x() == window.edge_limits[0]
    if loss == 'closed':
        edge = None
    elif loss == 'moved':
        edge = WindowEdge(1, (150, 500, 900, 800), edge.monitor, edge.device)
    else:
        edge = WindowEdge(2, edge.rect, edge.monitor, edge.device)
    window.poll_edge_anchor()
    assert window.anchor_target is None
    assert window.gravity.ground == window.ground_y()
    window.poll_edge_anchor()
    assert window.anchor_target is None
    window.close()


def test_heart_particle_lifecycle():
    h = HeartParticle(100, 100)
    assert h.opacity == 1.0
    alive = h.update(0.4)
    assert alive
    assert h.opacity < 1.0
    assert h.y < 100.0  # floated upwards
    
    alive = h.update(0.5)
    assert not alive  # lifetime expired
