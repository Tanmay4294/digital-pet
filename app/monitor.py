import sys
import ctypes
from ctypes import wintypes

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.UINT), ('dwTime', wintypes.DWORD)]

def idle_seconds() -> float:
    """
    Returns user inactivity duration in seconds using GetLastInputInfo.
    Guards against non-Windows platforms and API failures.
    """
    if sys.platform != 'win32':
        return 0.0
    try:
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        now = ctypes.windll.kernel32.GetTickCount()
        return ((now - info.dwTime) & 0xffffffff) / 1000.0
    except Exception:
        return 0.0
