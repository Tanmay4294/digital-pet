from unittest.mock import patch

from app import integrations


def test_pynput_injected_flag_does_not_replace_timestamp_clock(monkeypatch):
    monkeypatch.setattr(integrations, 'press_times', integrations.deque())
    with patch.object(integrations, '_pynput_keyboard') as keyboard:
        monitor = integrations.TypingMonitor()
        monitor.start()
        callback = keyboard.Listener.call_args.kwargs['on_press']
        callback(None, False)
        callback(None, True)
        monitor.stop()
    assert len(integrations.press_times) == 2
    assert all(isinstance(stamp, float) for stamp in integrations.press_times)
