import os
import sys
import subprocess
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtCore import Qt

def get_tray_icon() -> QIcon:
    """Returns application icon, loading assets/icon.png or generating dynamic fallback."""
    icon_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'assets', 'icon.png')
    if os.path.exists(icon_path):
        return QIcon(icon_path)

    # Dynamic fallback icon
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.fillRect(4, 4, 24, 24, QColor('#20d6c7'))
    p.end()
    return QIcon(pix)

class PetTrayIcon(QSystemTrayIcon):
    def __init__(self, window, parent=None):
        super().__init__(get_tray_icon(), parent)
        self.window = window
        self.setToolTip("Digital Cube Pet")

        self.menu = QMenu()
        self.action_show_hide = self.menu.addAction("Hide Pet", self.toggle_visibility)
        self.action_pause = self.menu.addAction("Pause Walk", self.toggle_pause)
        self.action_restart = self.menu.addAction("Restart Pet", self.restart_app)
        self.menu.addSeparator()
        self.action_quit = self.menu.addAction("Quit", QApplication.quit)

        self.setContextMenu(self.menu)
        self.activated.connect(self.on_activated)
        self.show()

    def toggle_visibility(self):
        if self.window.isVisible():
            self.window.hide()
            self.action_show_hide.setText("Show Pet")
        else:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()
            self.action_show_hide.setText("Hide Pet")

    def toggle_pause(self):
        self.window.toggle_pause()
        self.action_pause.setText("Resume Walk" if self.window.is_paused else "Pause Walk")

    def restart_app(self):
        """Restarts the application using the same executable and arguments."""
        python_exe = sys.executable
        # Prefer pythonw.exe if running under python.exe on Windows
        if sys.platform == 'win32' and python_exe.lower().endswith('python.exe'):
            pw = python_exe[:-10] + 'pythonw.exe'
            if os.path.exists(pw):
                python_exe = pw

        cmd = [python_exe, '-m', 'app.main']
        cwd = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        subprocess.Popen(cmd, cwd=cwd)
        QApplication.quit()

    def on_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.toggle_visibility()
