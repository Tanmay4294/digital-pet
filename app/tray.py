import os
import sys
import subprocess
from pathlib import Path
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtCore import Qt
from app.animation import PALETTE

if sys.platform == 'win32':
    import winreg
else:
    winreg = None

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
AUTOSTART_VALUE_NAME = 'CubePet'


def get_autostart_command() -> str:
    """Returns the command string to register in HKCU Run for per-user startup."""
    if getattr(sys, 'frozen', False):
        return f'"{sys.executable}"'
    python_exe = sys.executable
    if sys.platform == 'win32' and python_exe.lower().endswith('python.exe'):
        pw = python_exe[:-10] + 'pythonw.exe'
        if os.path.exists(pw):
            python_exe = pw
    repo_root = Path(__file__).resolve().parent.parent
    return f'"{python_exe}" -m app.main'


def set_autostart(enabled: bool, executable: str = '', run_key: str = RUN_KEY, value_name: str = AUTOSTART_VALUE_NAME) -> None:
    """
    Opt-in per-user Windows startup entry under HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run.
    Requires no admin permissions and is cleanly reversible.
    """
    if winreg is None:
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as h:
        if enabled:
            cmd = str(executable).strip()
            if not cmd:
                cmd = get_autostart_command()
            elif not cmd.startswith('"'):
                cmd = f'"{cmd}"'
            winreg.SetValueEx(h, value_name, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(h, value_name)
            except FileNotFoundError:
                pass


def is_autostart_enabled(run_key: str = RUN_KEY, value_name: str = AUTOSTART_VALUE_NAME) -> bool:
    """Checks whether the CubePet autostart registry entry exists."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_READ) as h:
            winreg.QueryValueEx(h, value_name)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def make_cube_icon(color_hex: str) -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    color = QColor(color_hex)
    for row in range(3):
        for col in range(3):
            p.fillRect(2 + col * 10, 2 + row * 10, 8, 8, color)
    p.end()
    return QIcon(pix)


def get_tray_icon() -> QIcon:
    """Returns application icon, loading assets/icon.png or generating dynamic fallback."""
    bundle_root = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(__file__)))
    candidates = (
        os.path.join(bundle_root, 'assets', 'icon.png'),
        os.path.join(bundle_root, '_internal', 'assets', 'icon.png'),
    )
    icon_path = next((path for path in candidates if os.path.exists(path)), candidates[0])
    if os.path.exists(icon_path):
        return QIcon(icon_path)

    # Dynamic fallback icon
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.fillRect(4, 4, 24, 24, QColor(PALETTE['tray_foreground']))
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
        self.action_dnd = self.menu.addAction("Do Not Disturb", self.toggle_dnd)
        self.action_dnd.setCheckable(True)
        self.action_dnd.setChecked(bool(self.window.state_context.get('dnd', False)))
        self.action_settings = self.menu.addAction("Settings", self.open_settings)
        self.action_restart = self.menu.addAction("Restart Pet", self.restart_app)
        self.menu.addSeparator()
        self.action_quit = self.menu.addAction("Quit", self.quit_app)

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

    def toggle_dnd(self):
        dnd = not bool(self.window.state_context.get('dnd', False))
        self.window.set_dnd(dnd)
        self.action_dnd.setChecked(dnd)

    def open_settings(self):
        self.window.open_settings()

    def quit_app(self):
        self.window.close()
        QApplication.quit()

    def restart_app(self):
        """Restarts the application using the same executable and arguments."""
        python_exe = sys.executable
        if sys.platform == 'win32' and python_exe.lower().endswith('python.exe'):
            pw = python_exe[:-10] + 'pythonw.exe'
            if os.path.exists(pw):
                python_exe = pw

        cmd = [python_exe, '-m', 'app.main']
        cwd = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.window.close()
        subprocess.Popen(cmd, cwd=cwd)
        QApplication.quit()

    def on_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.toggle_visibility()
