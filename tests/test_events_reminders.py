from types import SimpleNamespace
import pytest
from PySide6.QtWidgets import QApplication

from app.events import EventQueue, DownloadEvents, DownloadWatcher
from app.monitor import UsbMonitor
from app.timers import Reminders
from app.animation import PALETTE
from app.states import State
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_download_events_ignores_temp_files():
    seen = []
    handler = DownloadEvents(notify_candidate=seen.append)

    for fname in ['movie.crdownload', 'archive.part', 'setup.tmp']:
        handler.on_created(SimpleNamespace(is_directory=False, src_path=f'C:/Downloads/{fname}'))
    assert seen == []

    handler.on_created(SimpleNamespace(is_directory=False, src_path='C:/Downloads/report.pdf'))
    assert seen == ['C:/Downloads/report.pdf']


def test_download_watcher_stability_once(tmp_path):
    completed = []
    watcher = DownloadWatcher(watch_dir=tmp_path, on_complete=completed.append)

    target = tmp_path / 'installer.exe'
    target.write_bytes(b'12345')
    watcher.notify_candidate(str(target))

    # First poll records initial size; not yet stable
    assert watcher.poll_stable() == []
    assert completed == []

    # File grows before second poll -> still writing
    target.write_bytes(b'1234567890')
    assert watcher.poll_stable() == []
    assert completed == []

    # Size unchanged on third poll -> emits once
    assert watcher.poll_stable() == [str(target)]
    assert completed == [str(target)]

    # Subsequent polls do not re-emit
    assert watcher.poll_stable() == []
    assert completed == [str(target)]


def test_usb_monitor_no_startup_greeting_and_plug_unplug():
    drives = {'E:\\'}
    mon = UsbMonitor(snapshot_fn=lambda: drives)

    # First poll with no change -> no false greeting at startup
    added, removed = mon.poll()
    assert added == set()
    assert removed == set()

    # Plug F:\
    drives.add('F:\\')
    added, removed = mon.poll()
    assert added == {'F:\\'}
    assert removed == set()

    # Unplug F:\
    drives.remove('F:\\')
    added, removed = mon.poll()
    assert added == set()
    assert removed == {'F:\\'}


def test_reminders_monotonic_and_dnd_suppression():
    now = {'t': 100.0}
    rem = Reminders(intervals={'break': 60.0, 'water': 30.0, 'eyes': 20.0}, clock_fn=lambda: now['t'])

    assert rem.due() == []

    # Advance 25s -> 'eyes' due once
    now['t'] += 25.0
    assert rem.due() == ['eyes']
    # Immediate re-check does not nag
    assert rem.due() == []

    # Suppress for 95s (e.g. DND/fullscreen) -> nothing fires and timers pause/reschedule
    now['t'] += 3.0
    assert rem.due(suppressed=True) == []
    now['t'] += 95.0
    assert rem.due(suppressed=True) == []

    # Resume from suppression: paused 95s is shifted, so 'water' (was at 28s, needs 30s) is not yet due
    assert rem.due(suppressed=False) == []
    now['t'] += 3.0
    assert 'water' in rem.due(suppressed=False)


def test_overlay_events_queue_behind_critical_and_play(qapp):
    window = PetWindow()
    window.state = State.CRITICAL_BATTERY
    window.event_queue.push('download', {'path': 'test.zip'})

    # Should stay queued during CRITICAL_BATTERY
    window.update_physics(dt=0.016)
    assert len(window.event_queue) == 1
    assert len(window.overlay_props) == 0

    # Clear critical state -> queued download plays cyan parcel + confetti
    window.state = State.WALK
    window.update_physics(dt=0.016)
    assert len(window.event_queue) == 0
    assert window.overlay_color == PALETTE['download']
    assert len(window.overlay_props) == 1
    assert len(window.confetti_particles) > 0

    # Test USB plug and unplug visuals
    window.trigger_overlay_event('usb_plug')
    assert window.overlay_color == PALETTE['usb']

    window.trigger_overlay_event('usb_unplug')
    assert window.overlay_color == PALETTE['usb']
    assert len(window.shed_particles) > 0

    window.close()
