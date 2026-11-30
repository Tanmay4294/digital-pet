from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor

from app.cubes import make_cubes, Cube

class PetWindow(QWidget):
    def __init__(self, cubes=None):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(180, 160)

        # Position above the taskbar in the primary screen's work area
        primary_screen = QApplication.primaryScreen()
        if primary_screen:
            area = primary_screen.availableGeometry()
            self.move(area.left() + 60, area.bottom() - self.height() + 1)

        # Cube creature particles
        self.cubes = cubes if cubes is not None else make_cubes()

        # Render loop timer (~60 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def tick(self):
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw each particle cube
        cube_size = 8
        offset_x = 20
        offset_y = 20
        for cube in self.cubes:
            color = QColor(cube.color)
            painter.fillRect(int(cube.x) + offset_x, int(cube.y) + offset_y, cube_size, cube_size, color)
