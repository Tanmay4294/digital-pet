from unittest.mock import patch

from app.integrations import eligible_foreground_window


def test_eligible_window_uses_rect_without_title():
    with patch('app.integrations.sys.platform', 'win32'), \
         patch('app.integrations.win32gui') as gui, \
         patch('app.integrations.win32api') as api, \
         patch('app.integrations.win32con') as con:
        con.GWL_STYLE = 1
        con.WS_CAPTION = 2
        con.MONITOR_DEFAULTTONEAREST = 3
        gui.GetForegroundWindow.return_value = 10
        gui.IsWindowVisible.return_value = True
        gui.IsIconic.return_value = False
        gui.GetClassName.return_value = 'AppWindow'
        gui.GetWindowLong.return_value = 2
        gui.GetWindowPlacement.return_value = (0, 1, (), (), ())
        con.SW_SHOWMAXIMIZED = 3
        gui.GetWindowRect.return_value = (100, 100, 1000, 800)
        api.MonitorFromWindow.return_value = 5
        api.GetMonitorInfo.return_value = {'Work': (0, 0, 1200, 900)}
        assert eligible_foreground_window() == (100, 100, 1000, 800)
        gui.GetWindowText.assert_not_called()


def test_rejects_small_foreground_window():
    with patch('app.integrations.sys.platform', 'win32'), \
         patch('app.integrations.win32gui') as gui, \
         patch('app.integrations.win32api'), \
         patch('app.integrations.win32con') as con:
        con.GWL_STYLE = 1
        con.WS_CAPTION = 2
        gui.GetForegroundWindow.return_value = 10
        gui.IsWindowVisible.return_value = True
        gui.IsIconic.return_value = False
        gui.GetClassName.return_value = 'AppWindow'
        gui.GetWindowLong.return_value = 2
        gui.GetWindowPlacement.return_value = (0, 1, (), (), ())
        con.SW_SHOWMAXIMIZED = 3
        gui.GetWindowRect.return_value = (100, 100, 210, 190)
        assert eligible_foreground_window() is None


def test_accepts_restored_small_foreground_window():
    with patch('app.integrations.sys.platform', 'win32'), \
         patch('app.integrations.win32gui') as gui, \
         patch('app.integrations.win32api') as api, \
         patch('app.integrations.win32con') as con:
        con.GWL_STYLE = 1
        con.WS_CAPTION = 2
        con.MONITOR_DEFAULTTONEAREST = 3
        gui.GetForegroundWindow.return_value = 10
        gui.IsWindowVisible.return_value = True
        gui.IsIconic.return_value = False
        gui.GetClassName.return_value = 'AppWindow'
        gui.GetWindowLong.return_value = 2
        gui.GetWindowPlacement.return_value = (0, 1, (), (), ())
        con.SW_SHOWMAXIMIZED = 3
        gui.GetWindowRect.return_value = (100, 100, 300, 250)
        api.MonitorFromWindow.return_value = 5
        api.GetMonitorInfo.return_value = {'Work': (0, 0, 1200, 900)}
        assert eligible_foreground_window() == (100, 100, 300, 250)
