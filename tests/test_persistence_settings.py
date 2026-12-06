import sys
import pytest
from PySide6.QtWidgets import QApplication

from app.persistence import ROOT, save, load, load_settings
from app.settings import SettingsDialog
from app.tray import PetTrayIcon, set_autostart, is_autostart_enabled
from app.window import PetWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_persistence_appdata_root_and_atomic_save(tmp_path):
    assert 'CubePet' in str(ROOT)
    assert 'Program Files' not in str(ROOT)

    cfg_path = tmp_path / 'settings.json'
    assert load(cfg_path) == {}

    # Corrupt JSON returns {}
    cfg_path.write_text('{bad json', encoding='utf-8')
    assert load(cfg_path) == {}

    # Atomic save writes cleanly with no leftover .tmp files
    payload = {'pet_size': 12, 'speed': 72.0, 'dnd': True}
    save(payload, path=cfg_path)
    assert load(cfg_path) == payload
    assert list(tmp_path.glob('*.tmp')) == []


def test_window_restores_settings_on_restart(qapp, tmp_path):
    cfg_path = tmp_path / 'settings.json'
    w1 = PetWindow(settings_path=cfg_path)
    w1.set_pet_size(12)
    w1.set_pet_speed(64.0)
    w1.set_dnd(True)
    w1.deadlines = ['2026-12-31']
    w1.mood = 92.5
    w1.level = 4
    w1.reminders_enabled = {'break': False, 'water': True, 'eyes': False}
    w1.save_current_settings()
    w1.close()

    # Restart with new PetWindow loading same settings_path
    w2 = PetWindow(settings_path=cfg_path)
    assert w2.pet_size == 12
    assert w2.base_speed == 64.0
    assert w2.state_context['dnd'] is True
    assert w2.deadlines == ['2026-12-31']
    assert w2.mood == 92.5
    assert w2.level == 4
    assert w2.reminders_enabled == {'break': False, 'water': True, 'eyes': False}
    w2.close()


def test_settings_dialog_live_sliders_and_collect(qapp, tmp_path):
    cfg_path = tmp_path / 'settings.json'
    w = PetWindow(settings_path=cfg_path)
    dlg = SettingsDialog(w, load_settings(cfg_path))
    assert '#101010' in dlg.styleSheet()

    dlg.size_slider.setValue(11)
    assert w.pet_size == 11

    dlg.speed_slider.setValue(80)
    assert w.base_speed == 80.0

    assert dlg.size_slider.minimum() == 2
    dlg.size_slider.setValue(2)
    assert w.pet_size == 2
    dlg.chk_keep_still.setChecked(True)
    assert w.is_paused
    assert w.state_context['walking'] is False

    dlg.chk_dnd.setChecked(True)
    assert w.state_context['dnd'] is True

    dlg.deadline_input.setText('2026-12-25')
    dlg._add_deadline()

    collected = dlg.collect_settings()
    assert collected['speed'] == 80.0
    assert collected['pet_size'] == 2
    assert collected['keep_still'] is True
    assert collected['dnd'] is True
    assert '2026-12-25' in collected['deadlines']

    dlg.close()
    w.close()


def test_keep_still_and_minimum_size_persist(qapp, tmp_path):
    cfg_path = tmp_path / 'settings.json'
    window = PetWindow(settings_path=cfg_path)
    window.set_pet_size(1)
    assert window.pet_size == 2
    window.set_keep_still(True)
    window.save_current_settings()
    window.close()

    restored = PetWindow(settings_path=cfg_path)
    assert restored.pet_size == 2
    assert restored.is_paused
    assert restored.state_context['walking'] is False
    restored.close()


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows registry test')
def test_autostart_registry_reversible():
    test_val_name = 'CubePet_Test_Autostart'
    try:
        set_autostart(True, r'C:\Python\pythonw.exe', value_name=test_val_name)
        assert is_autostart_enabled(value_name=test_val_name) is True

        set_autostart(False, '', value_name=test_val_name)
        assert is_autostart_enabled(value_name=test_val_name) is False
    finally:
        set_autostart(False, '', value_name=test_val_name)


def test_tray_has_dnd_settings_and_quit(qapp, tmp_path):
    w = PetWindow(settings_path=tmp_path / 'settings.json')
    tray = PetTrayIcon(w)
    assert tray.action_show_hide is not None
    assert tray.action_dnd is not None
    assert tray.action_settings is not None
    assert tray.action_quit is not None

    tray.toggle_dnd()
    assert w.state_context['dnd'] is True
    assert tray.action_dnd.isChecked() is True

    tray.hide()
    w.close()
