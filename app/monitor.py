import sys
import ctypes
import socket
import threading
from ctypes import wintypes
from typing import Dict, Any, Optional, Tuple
import psutil
from app.animation import PALETTE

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


def battery_visual(percent: Optional[float], plugged: bool) -> Tuple[str, str]:
    """
    Maps battery percentage and AC plugged state to (mode, hex_color).
    Modes: 'normal', 'charging_fill', 'full_gold', 'critical_flash', 'cube_shed'.
    """
    if percent is None:
        return ('normal', PALETTE['walk'])
    if plugged:
        if percent >= 100:
            return ('full_gold', PALETTE['level_up'])
        return ('charging_fill', PALETTE['charging_visual'])
    if percent < 5:
        return ('critical_flash', PALETTE['battery_critical_visual'])
    if percent < 20:
        return ('cube_shed', PALETTE['battery_shed_visual'])
    return ('normal', PALETTE['walk'])


def is_online(host: str = '1.1.1.1', port: int = 443, timeout: float = 1.0) -> bool:
    """
    Tests internet reachability (non-Wi-Fi-specific) via TCP socket connect.
    Must be called from a worker thread, never inside paintEvent or GUI thread.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


class NetworkDebouncer:
    """
    Debounces online/offline transitions so transient packet drops do not flicker state.
    """
    def __init__(self, offline_count: int = 2, online_count: int = 2):
        self.offline_count = offline_count
        self.online_count = online_count
        self.consecutive_offline = 0
        self.consecutive_online = 0
        self.online = True

    def update(self, raw_online: bool) -> bool:
        if raw_online:
            self.consecutive_online += 1
            self.consecutive_offline = 0
            if self.consecutive_online >= self.online_count:
                self.online = True
        else:
            self.consecutive_offline += 1
            self.consecutive_online = 0
            if self.consecutive_offline >= self.offline_count:
                self.online = False
        return self.online


class NetworkMonitor:
    """
    Runs non-blocking connectivity checks in a background daemon thread.
    """
    def __init__(self, interval: float = 5.0, probe_fn=is_online):
        self.interval = interval
        self.probe_fn = probe_fn
        self.debouncer = NetworkDebouncer()
        self._lock = threading.Lock()
        self._online = True
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def online(self) -> bool:
        with self._lock:
            return self._online

    def check_once(self) -> bool:
        raw = self.probe_fn()
        debounced = self.debouncer.update(raw)
        with self._lock:
            self._online = debounced
        return debounced

    def _run(self):
        while not self._stop_event.is_set():
            self.check_once()
            self._stop_event.wait(self.interval)

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="NetworkMonitor")
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=0.5)
            self._thread = None


def removable_drives() -> set:
    """
    Returns currently mounted removable storage drive letters/paths.
    Caveat: non-storage USB peripherals are not covered by disk partitions.
    """
    try:
        return {
            p.device for p in psutil.disk_partitions(all=False)
            if 'removable' in p.opts.lower()
        }
    except Exception:
        return set()


class UsbMonitor:
    """
    Compares removable-drive snapshots every ~3s.
    Captures initial snapshot on creation so startup never emits false greetings.
    """
    def __init__(self, snapshot_fn=removable_drives):
        self.snapshot_fn = snapshot_fn
        self.known_drives = set(self.snapshot_fn())

    def poll(self) -> Tuple[set, set]:
        """Returns (added_drives, removed_drives) since last poll."""
        current = set(self.snapshot_fn())
        added = current - self.known_drives
        removed = self.known_drives - current
        self.known_drives = current
        return added, removed
