import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable, Deque, Dict, Optional, Set, Tuple

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

IGNORED_EXTENSIONS = ('.crdownload', '.part', '.tmp')


class EventQueue:
    """
    Bounded queue for short-lived overlay events (e.g., download, usb_plug, usb_unplug)
    with per-event cooldowns so events queue behind critical alerts or DND
    without flooding the pet.
    """
    def __init__(self, max_size: int = 8, cooldown_seconds: float = 2.0):
        self.max_size = max_size
        self.cooldown_seconds = cooldown_seconds
        self._queue: Deque[Tuple[str, dict]] = deque()
        self._last_emitted: Dict[str, float] = {}
        self._lock = threading.Lock()

    def push(self, event_type: str, payload: Optional[dict] = None) -> bool:
        now = time.monotonic()
        with self._lock:
            last = self._last_emitted.get(event_type, -1e9)
            if now - last < self.cooldown_seconds:
                return False
            if len(self._queue) >= self.max_size:
                self._queue.popleft()
            self._queue.append((event_type, payload or {}))
            self._last_emitted[event_type] = now
            return True

    def pop(self) -> Optional[Tuple[str, dict]]:
        with self._lock:
            if self._queue:
                return self._queue.popleft()
            return None

    def __len__(self) -> int:
        with self._lock:
            return len(self._queue)


class DownloadEvents(FileSystemEventHandler):
    """Watchdog handler filtering out partial/temporary browser downloads."""
    def __init__(self, notify_candidate: Callable[[str], None]):
        super().__init__()
        self.notify_candidate = notify_candidate

    def _handle_path(self, src_path: str):
        name = Path(src_path).name.lower()
        if not name.endswith(IGNORED_EXTENSIONS):
            self.notify_candidate(src_path)

    def on_created(self, event):
        if not event.is_directory:
            self._handle_path(event.src_path)

    def on_moved(self, event):
        if not event.is_directory and hasattr(event, 'dest_path'):
            self._handle_path(event.dest_path)


class DownloadWatcher:
    """
    Watches the Downloads folder using watchdog and verifies file size stability
    across polls before emitting a download-complete event once per file.
    """
    def __init__(self, watch_dir: Optional[Path] = None, on_complete: Optional[Callable[[str], None]] = None):
        self.watch_dir = Path(watch_dir) if watch_dir else (Path.home() / 'Downloads')
        self.on_complete = on_complete
        self._candidates: Dict[str, int] = {}
        self._completed: Set[str] = set()
        self._lock = threading.Lock()
        self._observer: Optional[Observer] = None

    def notify_candidate(self, path: str):
        with self._lock:
            if path not in self._completed and path not in self._candidates:
                self._candidates[path] = -1

    def poll_stable(self) -> list:
        """
        Checks candidate files; if size is >= 0 and unchanged since previous poll,
        marks completed and invokes on_complete once.
        """
        completed_now = []
        with self._lock:
            to_remove = []
            for path_str, prev_size in list(self._candidates.items()):
                p = Path(path_str)
                if not p.exists() or not p.is_file():
                    to_remove.append(path_str)
                    continue
                try:
                    cur_size = p.stat().st_size
                except OSError:
                    continue

                if prev_size >= 0 and cur_size == prev_size:
                    self._completed.add(path_str)
                    to_remove.append(path_str)
                    completed_now.append(path_str)
                else:
                    self._candidates[path_str] = cur_size

            for path_str in to_remove:
                self._candidates.pop(path_str, None)

        if self.on_complete:
            for path_str in completed_now:
                self.on_complete(path_str)
        return completed_now

    def start(self):
        if not self.watch_dir.exists() or self._observer is not None:
            return
        handler = DownloadEvents(self.notify_candidate)
        obs = Observer()
        obs.schedule(handler, str(self.watch_dir), recursive=False)
        obs.daemon = True
        obs.start()
        self._observer = obs

    def stop(self):
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=1.0)
            self._observer = None
