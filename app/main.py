import sys
import os
import time
import subprocess
import ctypes
from ctypes import wintypes
from pathlib import Path

def setup_crash_logging():
    """Sets up crash logging to %APPDATA%/CubePet/crash.log."""
    appdata = os.environ.get('APPDATA', '')
    log_dir = Path(appdata) / 'CubePet' if appdata else Path.home() / '.cubepet'
    log_dir.mkdir(parents=True, exist_ok=True)
    crash_file = log_dir / 'crash.log'

    def excepthook(exc_type, exc_value, exc_tb):
        import traceback
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            with open(crash_file, 'a', encoding='utf-8') as f:
                f.write(f"\n--- Crash on {time.ctime()} ---\n{msg}")
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = excepthook

def attach_to_default_desktop():
    """
    On Windows, ensures the thread is attached to the interactive user 'Default' desktop
    so GUI windows visibly appear on the user's screen even if launched from background sessions.
    """
    if sys.platform == 'win32':
        try:
            user32 = ctypes.windll.user32
            # OpenDesktopW with DESKTOP_ALL (0x01FF)
            h_default = user32.OpenDesktopW("Default", 0, False, 0x01FF)
            if h_default:
                user32.SetThreadDesktop(h_default)
        except Exception:
            pass

class SingleInstanceLock:
    """Named Win32 mutex to prevent multiple instances from running concurrently."""
    def __init__(self, name="CubePet_SingleInstance_Mutex_Global"):
        self.name = name
        self.mutex = None
        self.already_running = False

        if sys.platform == 'win32':
            kernel32 = ctypes.windll.kernel32
            kernel32.SetLastError(0)
            ERROR_ALREADY_EXISTS = 183
            self.mutex = kernel32.CreateMutexW(None, True, self.name)
            if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
                self.already_running = True

    def release(self):
        if self.mutex and sys.platform == 'win32':
            ctypes.windll.kernel32.ReleaseMutex(self.mutex)
            ctypes.windll.kernel32.CloseHandle(self.mutex)
            self.mutex = None

def run_until_exit(app, tray, lock):
    try:
        result = app.exec()
    finally:
        lock.release()
    if tray.restart_requested:
        if getattr(sys, 'frozen', False):
            subprocess.Popen([sys.executable])
        else:
            executable = Path(sys.executable)
            if executable.name.lower() == 'python.exe' and executable.with_name('pythonw.exe').exists():
                executable = executable.with_name('pythonw.exe')
            subprocess.Popen([str(executable), '-m', 'app.main'], cwd=Path(__file__).resolve().parent.parent)
    return result


def main():
    setup_crash_logging()
    attach_to_default_desktop()

    lock = SingleInstanceLock()
    if lock.already_running:
        print("Digital Cube Pet is already running. Exiting duplicate instance.")
        if sys.platform == 'win32':
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, "Digital Cube Pet")
            if hwnd:
                user32.ShowWindow(hwnd, 5) # SW_SHOW
                user32.SetForegroundWindow(hwnd)
        return 0

    from PySide6.QtWidgets import QApplication
    from app.window import PetWindow
    from app.tray import PetTrayIcon

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    w = PetWindow()
    w.setWindowTitle("Digital Cube Pet")
    w.show()
    w.raise_()
    w.activateWindow()

    # Create persistent system tray icon
    tray = PetTrayIcon(w, parent=app)
    w.tray = tray

    return run_until_exit(app, tray, lock)

if __name__ == '__main__':
    sys.exit(main())
