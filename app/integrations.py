import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import sys
import threading
import time
from collections import deque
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

try:
    from pynput import keyboard as _pynput_keyboard
except Exception:
    _pynput_keyboard = None

try:
    from pycaw.pycaw import AudioUtilities
except Exception:
    AudioUtilities = None

try:
    import numpy as _np
    import soundcard as _soundcard
except Exception:
    _np = None
    _soundcard = None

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
    if name in (
        'code.exe', 'cursor.exe', 'devenv.exe',
        'windowsterminal.exe', 'pycharm64.exe', 'idea64.exe', 'rider64.exe',
    ):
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

        # Do not treat ordinary maximized windows with a titlebar/caption as fullscreen
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        has_caption = (style & win32con.WS_CAPTION) == win32con.WS_CAPTION
        if has_caption and style & win32con.WS_MAXIMIZE:
            return False

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        ml, mt, mr, mb = monitor_rect
        return left <= ml and top <= mt and right >= mr and bottom >= mb
    except Exception:
        return False


def is_fullscreen_active(pet_hwnd: Optional[int] = None) -> bool:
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
        if pet_hwnd and win32api.MonitorFromWindow(pet_hwnd, win32con.MONITOR_DEFAULTTONEAREST) != hmon:
            return False
        info = win32api.GetMonitorInfo(hmon)
        monitor_rect = info['Monitor']
        return foreground_covers_monitor(monitor_rect, hwnd=hwnd)
    except Exception:
        return False


@dataclass(frozen=True)
class WindowEdge:
    hwnd: int
    rect: tuple
    monitor: tuple
    device: str


def foreground_edge() -> Optional[WindowEdge]:
    """Read the visible frame and native monitor geometry without window titles."""
    if sys.platform != 'win32' or win32gui is None or win32api is None:
        return None
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
            return None
        if win32gui.GetClassName(hwnd) in SHELL_WINDOW_CLASSES:
            return None
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        if (style & win32con.WS_CAPTION) != win32con.WS_CAPTION or win32gui.GetWindowPlacement(hwnd)[1] == win32con.SW_SHOWMAXIMIZED:
            return None
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        # Small restored windows are valid sit targets; reject only tiny popups.
        if right - left < 120 or bottom - top < 100:
            return None
        monitor = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        info = win32api.GetMonitorInfo(monitor)
        work = info['Work']
        # Avoid windows touching the taskbar/work-area boundaries, where a top anchor
        # could place the pet off-screen or over shell UI.
        if right <= work[0] or left >= work[2] or bottom <= work[1] or top >= work[3]:
            return None
        frame = wintypes.RECT()
        # Extended frame bounds exclude invisible resize borders on Windows.
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), 9, ctypes.byref(frame), ctypes.sizeof(frame)
        ) == 0:
            left, top, right, bottom = frame.left, frame.top, frame.right, frame.bottom
        return WindowEdge(hwnd, (left, top, right, bottom), info.get('Monitor', work), info.get('Device', ''))
    except Exception:
        return None


def eligible_foreground_window() -> Optional[Tuple[int, int, int, int]]:
    edge = foreground_edge()
    return edge.rect if edge else None


# --- Task 5.3: Privacy-safe Typing Cadence Monitor ---
press_times: deque = deque()
_press_lock = threading.Lock()


def on_press(key, clock_fn=time.monotonic):
    """
    Records only the monotonic timestamp of a keypress.
    The key value itself is deliberately discarded (never logged or persisted).
    """
    del key  # privacy: discard key content immediately
    now = clock_fn()
    with _press_lock:
        press_times.append(now)
        while press_times and now - press_times[0] > 3.0:
            press_times.popleft()


def typing_rate(clock_fn=time.monotonic) -> float:
    """Returns keys per second over the last 3-second rolling window."""
    now = clock_fn()
    with _press_lock:
        while press_times and now - press_times[0] > 3.0:
            press_times.popleft()
        return len(press_times) / 3.0


class TypingMonitor:
    """Optional background keyboard listener that counts key timestamps only."""
    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self._listener = None

    def start(self):
        if not self.enabled or _pynput_keyboard is None or self._listener is not None:
            return
        try:
            # pynput 1.8 supplies an injected-event flag as its second argument.
            self._listener = _pynput_keyboard.Listener(on_press=lambda key, injected=False: on_press(key))
            self._listener.daemon = True
            self._listener.start()
        except Exception:
            self._listener = None

    def stop(self):
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

    def set_enabled(self, enabled: bool):
        self.enabled = bool(enabled)
        if self.enabled:
            self.start()
        else:
            self.stop()
            with _press_lock:
                press_times.clear()

    def rate(self) -> float:
        if not self.enabled:
            return 0.0
        return typing_rate()


# --- Task 5.4: Audio Session Detection (pycaw fallback) ---
def audio_session_count() -> int:
    """
    Approximate playback detection via pycaw active audio sessions (State == 1).
    Does not measure audio amplitude/FFT (which requires WASAPI loopback).
    """
    if AudioUtilities is None:
        return 0
    try:
        return sum(1 for s in AudioUtilities.GetAllSessions() if s.State == 1)
    except Exception:
        return 0


def loopback_audio_level(samples) -> float:
    """Convert one transient system-output sample block to normalized RMS intensity."""
    if _np is None or samples is None:
        return 0.0
    try:
        values = _np.asarray(samples, dtype=_np.float32)
        if values.size == 0:
            return 0.0
        rms = float(_np.sqrt(_np.mean(_np.square(values))))
        return max(0.0, min(1.0, rms * 8.0))
    except Exception:
        return 0.0


def loopback_audio_bands(samples, sample_rate: int = 44100):
    """Return normalized bass (20–250 Hz) and treble (6–20 kHz) energy."""
    if _np is None or samples is None:
        return 0.0, 0.0
    try:
        values = _np.asarray(samples, dtype=_np.float32)
        if values.size == 0:
            return 0.0, 0.0
        mono = values.mean(axis=1) if values.ndim > 1 else values
        spectrum = _np.abs(_np.fft.rfft(mono * _np.hanning(len(mono)))) ** 2
        frequencies = _np.fft.rfftfreq(len(mono), d=1.0 / sample_rate)
        total = float(spectrum.sum())
        if total <= 1e-12:
            return 0.0, 0.0
        rms_level = loopback_audio_level(values)
        bass_power = float(spectrum[(frequencies >= 20) & (frequencies < 250)].sum())
        treble_power = float(spectrum[(frequencies >= 6000) & (frequencies <= 20000)].sum())
        return (
            rms_level * min(1.0, max(0.0, bass_power / total) ** 0.5),
            rms_level * min(1.0, max(0.0, treble_power / total) ** 0.5),
        )
    except Exception:
        return 0.0, 0.0


class AudioMonitor:
    """Sample loopback loudness off the GUI thread; retain only the current RMS level."""
    def __init__(self, interval: float = 0.02, enabled: bool = True):
        self.interval = interval
        self.enabled = bool(enabled)
        self._lock = threading.Lock()
        self._active = False
        self._session_count = 0
        self._level = 0.0
        self._beat = 0.0
        self._bass_level = 0.0
        self._treble_level = 0.0
        self._last_onset_time = 0.0
        self._beat_intervals = deque(maxlen=9)
        self._bpm = 0.0
        self._last_audio_time = 0.0
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._active

    @property
    def session_count(self) -> int:
        with self._lock:
            return self._session_count

    @property
    def level(self) -> float:
        with self._lock:
            return self._level

    @property
    def beat(self) -> float:
        """Recent positive loudness spikes, decaying quickly between beats."""
        with self._lock:
            return self._beat

    @property
    def bpm(self) -> float:
        """Smoothed tempo from repeated loopback onsets; zero until locked."""
        with self._lock:
            if time.monotonic() - self._last_audio_time > 2.0:
                return 0.0
            return self._bpm

    @staticmethod
    def _open_loopback_recorder():
        if _soundcard is None:
            return None, None
        try:
            speaker = _soundcard.default_speaker()
            microphone = _soundcard.get_microphone(speaker.name, include_loopback=True)
            context = microphone.recorder(samplerate=44100, blocksize=2048)
            return context, context.__enter__()
        except Exception:
            return None, None

    @staticmethod
    def _close_loopback_recorder(context):
        if context is not None:
            try:
                context.__exit__(None, None, None)
            except Exception:
                pass

    def _run(self):
        com_init = False
        try:
            import comtypes
            comtypes.CoInitialize()
            com_init = True
        except Exception:
            pass
        recorder_context, recorder = self._open_loopback_recorder()
        last_session_poll = 0.0
        last_device_refresh = time.monotonic()
        try:
            while not self._stop_event.is_set():
                now = time.monotonic()
                if recorder is not None and now - last_device_refresh >= 5.0:
                    self._close_loopback_recorder(recorder_context)
                    recorder_context, recorder = self._open_loopback_recorder()
                    last_device_refresh = now

                if recorder is None and now - last_device_refresh >= 2.0:
                    recorder_context, recorder = self._open_loopback_recorder()
                    last_device_refresh = now

                level = 0.0
                bass_level = 0.0
                treble_level = 0.0
                loopback_available = recorder is not None
                if recorder is not None:
                    try:
                        # Audio frames are reduced to RMS immediately, then discarded.
                        samples = recorder.record(numframes=2048)
                        level = loopback_audio_level(samples)
                        bass_level, treble_level = loopback_audio_bands(samples)
                    except Exception:
                        self._close_loopback_recorder(recorder_context)
                        recorder_context, recorder = None, None
                        last_device_refresh = now

                if now - last_session_poll >= 1.0:
                    cnt = audio_session_count()
                    last_session_poll = now
                else:
                    with self._lock:
                        cnt = self._session_count

                with self._lock:
                    self._session_count = cnt
                    if loopback_available:
                        previous_level = self._level
                        previous_bass = self._bass_level
                        previous_treble = self._treble_level
                        if level >= 0.025:
                            self._last_audio_time = now
                        self._level = max(level, self._level * 0.82)
                        self._bass_level = bass_level
                        self._treble_level = treble_level
                        # Preserve each short RMS block's attack as a beat pulse.
                        # The exponential tail lets the UI consume it smoothly.
                        rise = max(0.0, level - previous_level)
                        bass_rise = max(0.0, bass_level - previous_bass)
                        treble_rise = max(0.0, treble_level - previous_treble)
                        pulse = min(1.0, max(rise * 8.0, bass_rise * 10.0, treble_rise * 10.0)) ** 1.3
                        self._beat = max(pulse, self._beat * 0.84)
                        if pulse >= 0.45 and now - self._last_onset_time >= 0.28:
                            if self._last_onset_time > 0.0:
                                interval = now - self._last_onset_time
                                if 0.30 <= interval <= 1.50:
                                    self._beat_intervals.append(interval)
                                    if len(self._beat_intervals) >= 3:
                                        ordered = sorted(self._beat_intervals)
                                        median = ordered[len(ordered) // 2]
                                        consistent = [v for v in ordered if abs(v - median) <= median * 0.22]
                                        if len(consistent) >= 3:
                                            estimate = 60.0 / (sum(consistent) / len(consistent))
                                            self._bpm = estimate if self._bpm == 0.0 else self._bpm * 0.7 + estimate * 0.3
                            self._last_onset_time = now
                        self._active = now - self._last_audio_time < 0.15
                    else:
                        # Session presence remains a visible fallback if loopback cannot open.
                        self._level = 0.35 if cnt > 0 else 0.0
                        self._beat *= 0.84
                        self._active = cnt > 0
                self._stop_event.wait(self.interval)
        finally:
            self._close_loopback_recorder(recorder_context)
            if com_init:
                try:
                    import comtypes
                    comtypes.CoUninitialize()
                except Exception:
                    pass

    def start(self):
        if not self.enabled:
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="AudioMonitor")
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=0.5)
            self._thread = None
        with self._lock:
            self._session_count = 0
            self._active = False
            self._level = 0.0
            self._beat = 0.0
            self._bass_level = 0.0
            self._treble_level = 0.0
            self._last_onset_time = 0.0
            self._beat_intervals.clear()
            self._bpm = 0.0
            self._last_audio_time = 0.0

    def set_enabled(self, enabled: bool):
        self.enabled = bool(enabled)
        if self.enabled:
            self.start()
        else:
            self.stop()
