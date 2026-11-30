import os
import sys
from pathlib import Path
import win32com.client

def create_start_menu_shortcut():
    """
    Registers 'Digital Pet' in the Windows Start Menu programs directory
    so it appears immediately in Windows Search and Start Menu.
    Launches via pythonw.exe without opening a terminal/console window.
    Always runs the latest source code from the repository.
    """
    app_dir = Path(__file__).parent.resolve()
    venv_pythonw = app_dir / '.venv' / 'Scripts' / 'pythonw.exe'
    icon_path = app_dir / 'assets' / 'icon.ico'

    # Fallback to system pythonw if venv not found
    if not venv_pythonw.exists():
        venv_pythonw = Path(sys.executable).parent / 'pythonw.exe'

    # User's Start Menu Programs folder
    appdata = os.environ.get('APPDATA', '')
    if not appdata:
        appdata = str(Path.home() / 'AppData' / 'Roaming')
    programs_dir = Path(appdata) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs'
    programs_dir.mkdir(parents=True, exist_ok=True)
    shortcut_path = programs_dir / 'Digital Pet.lnk'

    shell = win32com.client.Dispatch('WScript.Shell')
    shortcut = shell.CreateShortCut(str(shortcut_path))
    shortcut.TargetPath = str(venv_pythonw)
    shortcut.Arguments = '-m app.main'
    shortcut.WorkingDirectory = str(app_dir)
    shortcut.WindowStyle = 1 # Normal window
    shortcut.Description = "Digital Cube Pet - Interactive Windows Companion"
    if icon_path.exists():
        shortcut.IconLocation = f"{icon_path},0"
    shortcut.Save()

    print(f"Shortcut created successfully at: {shortcut_path}")
    print(f"Target: {venv_pythonw} -m app.main")
    print(f"Working Directory: {app_dir}")
    print(f"Icon: {icon_path}")
    return str(shortcut_path)

if __name__ == '__main__':
    create_start_menu_shortcut()
