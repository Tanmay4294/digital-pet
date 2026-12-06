import sys
from typing import Optional, Set, Tuple
import psutil

if sys.platform == 'win32':
    import win32api
    import win32con
    import win32gui
    import win32process
else:
    win32api = None
    win32con = None
    win32gui = None
    win32process = None

BROWSER_PROCESSES: Set[str] = {
    'chrome.exe',
    'msedge.exe',
    'firefox.exe',
    'brave.exe',
    'opera.exe',
    'vivaldi.exe',
    'arc.exe',
}

DEFAULT_GAME_ALLOWLIST: Set[str] = {
    'steam.exe',
    'valorant.exe',
    'minecraft.exe',
    'cs2.exe',
    'eldenring.exe',
    'cyberpunk2077.exe',
}

SHELL_WINDOW_CLASSES: Set[str] = {
    'Progman',
    'WorkerW',
    'Shell_TrayWnd',
    'Shell_SecondaryTrayWnd',
}


def active_process_name() -> str:
    """
    Returns lowercase executable name of the foreground window's process,
    or '' on failure or non-Windows platforms. Never terminates processes.
    """
    if sys.platform != 'win32' or win32gui is None:
        return ''
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return ''
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if not pid:
            return ''
        return psutil.Process(pid).name().lower()
    except (OSError, psutil.Error, Exception):
        return ''


def map_app_prop(process_name: str, game_allowlist: Optional[Set[str]] = None) -> Optional[str]:
    """
    Maps a foreground process name to a cube prop ('laptop', 'globe', 'headphones'),
    falling back to None for unknown applications.
    """
    name = (process_name or '').strip().lower()
    if not name:
        return None
    if name in ('code.exe', 'cursor.exe', 'devenv.exe'):
        return 'laptop'
    if name in BROWSER_PROCESSES:
        return 'globe'
    allowlist = game_allowlist if game_allowlist is not None else DEFAULT_GAME_ALLOWLIST
    if name in {g.lower() for g in allowlist}:
        return 'headphones'
    return None


def foreground_covers_monitor(
    monitor_rect: Tuple[int, int, int, int],
    hwnd: Optional[int] = None,
) -> bool:
    """
    Checks whether the foreground window covers the given monitor_rect,
    excluding minimized windows, shell/desktop windows, and ordinary maximized windows.
    """
    if sys.platform != 'win32' or win32gui is None:
        return False
    try:
        if hwnd is None:
            hwnd = win32gui.GetForegroundWindow()
        if not hwnd or win32gui.IsIconic(hwnd) or not win32gui.IsWindowVisible(hwnd):
            return False

        cls = win32gui.GetClassName(hwnd)
        if cls in SHELL_WINDOW_CLASSES:
            return False

        title = win32gui.GetWindowText(hwnd)
        if title == 'Digital Cube Pet':
            return False

        # Do not treat ordinary maximized windows with a titlebar/caption as fullscreen
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        has_caption = (style & win32con.WS_CAPTION) == win32con.WS_CAPTION
        if has_caption and win32gui.IsZoomed(hwnd):
            return False

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        ml, mt, mr, mb = monitor_rect
        return left <= ml and top <= mt and right >= mr and bottom >= mb
    except Exception:
        return False


def is_fullscreen_active() -> bool:
    """
    Inspects the monitor containing the current foreground window and returns True
    only if the foreground window is a true fullscreen window covering that monitor.
    """
    if sys.platform != 'win32' or win32gui is None or win32api is None:
        return False
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return False
        hmon = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        info = win32api.GetMonitorInfo(hmon)
        monitor_rect = info['Monitor']
        return foreground_covers_monitor(monitor_rect, hwnd=hwnd)
    except Exception:
        return False
