import sys
import ctypes
from ctypes import wintypes
from typing import Dict, Any, Optional
import psutil

# Prime the first cpu reading as per blueprint specification
psutil.cpu_percent(interval=None)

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

def system_snapshot() -> Dict[str, Any]:
    """
    Samples CPU, RAM, battery percent, and plugged status.
    Handles missing battery hardware gracefully.
    """
    try:
        b = psutil.sensors_battery()
    except Exception:
        b = None

    try:
        cpu = psutil.cpu_percent(interval=None)
    except Exception:
        cpu = 0.0

    try:
        ram = psutil.virtual_memory().percent
    except Exception:
        ram = 0.0

    return dict(
        cpu=cpu,
        ram=ram,
        battery=b.percent if b else None,
        plugged=b.power_plugged if b else False
    )

class CpuHysteresis:
    """
    Hysteresis filter for CPU panic state:
    Enter panic: >= 90% sustained for 3 samples.
    Exit panic: <= 80% sustained for 5 samples.
    """
    def __init__(self, enter_threshold: float = 90.0, enter_count: int = 3,
                 exit_threshold: float = 80.0, exit_count: int = 5):
        self.enter_threshold = enter_threshold
        self.enter_count = enter_count
        self.exit_threshold = exit_threshold
        self.exit_count = exit_count
        self.high_samples = 0
        self.low_samples = 0
        self.in_panic = False

    def update(self, cpu_val: float) -> bool:
        if cpu_val >= self.enter_threshold:
            self.high_samples += 1
            self.low_samples = 0
            if self.high_samples >= self.enter_count:
                self.in_panic = True
        elif cpu_val <= self.exit_threshold:
            self.low_samples += 1
            self.high_samples = 0
            if self.low_samples >= self.exit_count:
                self.in_panic = False
        else:
            # Between exit and enter thresholds: retain current state and reset count
            self.high_samples = 0
            self.low_samples = 0
        return self.in_panic
