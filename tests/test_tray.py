import pytest
from app.main import SingleInstanceLock
from app.tray import PetTrayIcon
from app.window import PetWindow
from PySide6.QtWidgets import QApplication

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

def test_single_instance_lock():
    lock1 = SingleInstanceLock(name="CubePet_Test_Mutex_12345")
    assert not lock1.already_running

    lock2 = SingleInstanceLock(name="CubePet_Test_Mutex_12345")
    assert lock2.already_running

    lock1.release()
    lock2.release()

def test_tray_icon_and_actions(qapp, tmp_path):
    window = PetWindow(settings_path=tmp_path / 'settings.json')
    tray = PetTrayIcon(window)
    assert tray is not None
    assert tray.toolTip() == "Digital Cube Pet"

    # Test toggle visibility
    assert window.isVisible() or not window.isVisible()
    window.show()
    assert window.isVisible()
    tray.toggle_visibility()
    assert not window.isVisible()
    tray.toggle_visibility()
    assert window.isVisible()

    # Test toggle pause
    assert not window.is_paused
    tray.toggle_pause()
    assert window.is_paused
    tray.toggle_pause()
    assert not window.is_paused

    tray.hide()
    window.close()

@pytest.mark.parametrize('frozen', [False, True])
def test_restart_releases_mutex_before_launch(qapp, monkeypatch, tmp_path, frozen):
    import sys
    from unittest.mock import Mock
    from app.main import run_until_exit

    window = PetWindow(settings_path=tmp_path / 'settings.json')
    tray = PetTrayIcon(window)
    lock = SingleInstanceLock(name='CubePet_Test_Restart')
    launches = []

    def launch(cmd, **kwargs):
        replacement = SingleInstanceLock(name=lock.name)
        try:
            assert not replacement.already_running
            launches.append(cmd)
        finally:
            replacement.release()

    def trigger_restart():
        tray.action_restart.trigger()
        return 0

    monkeypatch.setattr(sys, 'frozen', frozen, raising=False)
    monkeypatch.setattr('app.main.subprocess.Popen', launch)
    assert run_until_exit(Mock(exec=trigger_restart), tray, lock) == 0
    from pathlib import Path
    pythonw = Path(sys.executable).with_name('pythonw.exe')
    source_exe = str(pythonw) if pythonw.exists() else sys.executable
    assert launches == [[sys.executable] if frozen else [source_exe, '-m', 'app.main']]
    tray.hide()
