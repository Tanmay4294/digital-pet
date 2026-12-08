# Digital Cube Pet

A Windows desktop companion made from a procedurally animated grid of cubes. It lives above the desktop, walks along the work area, and responds to system state and user interactions.

![Digital Cube Pet screenshot](assets/live_verification.png)


## What's new

- Music now takes priority over normal charging, so the pet keeps its existing beat-synced dance and rainbow colors while charging. Critical battery and CPU panic still take priority.
- Window sitting now accounts for display scaling, walks across a restored window's top edge, and falls back to the taskbar when that window closes or minimizes. Feature 26 is sit-only, without behind-window peeking.
- Tray restart now starts a fresh Python or packaged app after releasing the single-instance lock.
- The Windows dependency list is UTF-8 and limited to the project's direct packages. Rendering, battery, reminders, and music behavior live in separate modules.
- Automated Windows coverage includes window edge placement, restart behavior, and dependency installation. Interactive hardware and clean-machine checks remain in the QA matrix below.


## Install and run from source

Requirements: Windows 10/11 and Python 3.11 or later.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.main
```

Run the automated tests with `python -m pytest -q`.

## Build the Windows app

Build on Windows using the same architecture as the target system:

```powershell
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm CubePet.spec
```

The first release build is an **onedir** bundle at `dist\CubePet\CubePet.exe`. Distribute the complete `dist\CubePet` directory (zip it as a unit); do not distribute the EXE by itself. Verify it on a clean Windows machine without Python before considering a one-file build.

## Controls and settings

- Drag the pet to move it; click it to make it jump.
- Right-click for Feed, Play, Timer, Settings, pause, and quit actions.
- The tray menu supports show/hide, pause, Do Not Disturb, settings, restart, and quit.
- Settings include size, walking speed, timer duration, startup, reminders, privacy-safe typing cadence, optional system-audio level reactions, and active-window anchoring.
- Pet needs, XP, level, and preferences are saved to `%APPDATA%\CubePet\settings.json`.

## Privacy

Typing monitoring is optional. When enabled, the app keeps only recent monotonic keypress timestamps to estimate cadence; it discards key values and never stores or transmits typed text, passwords, or window titles. Active-window anchoring inspects visibility, style, size, and rectangle only; it does not read window titles. Optional music monitoring samples the default system output through WASAPI loopback on a worker thread, reduces each short-lived sample block to an RMS level, and immediately discards the samples. Audio is never saved or transmitted; disabling music monitoring stops capture.

## Known limitations

- Music animation follows live loudness from the default output device; pycaw session presence provides a visible fallback if loopback cannot open.
- Feature 26 is **sit only**. The pet can walk along a restored foreground window and falls to the taskbar when it loses that edge. Peeking is omitted.
- Windows battery, multi-monitor, DPI, sleep/resume, USB, download, and autostart behavior require manual Windows QA.
- The project has no verified clean-machine run or published executable release yet.

## QA status and release matrix

Run automated tests on Windows with `python -m pytest -q`. The workflow in `.github/workflows/windows.yml` runs these tests and builds the onedir app on Windows. Manual verification is still required:

| Scenario | Status |
| --- | --- |
| No battery hardware; plugged and critical battery | Pending Windows QA |
| CPU panic and recovery | Pending Windows QA |
| Offline and reconnect | Pending Windows QA |
| Download temp-to-final; USB insert/remove | Pending Windows QA |
| Multi-monitor placement and taskbar moved | Pending Windows QA |
| 100%, 150%, and 200% display scaling | Pending Windows QA |
| Sleep/resume and fullscreen hide/restore | Pending Windows QA |
| DND, focus mode, and startup disabled/enabled | Pending Windows QA |
| Music sessions, typing monitoring off, no audio | Pending Windows QA |
| Tray quit, autostart, and bundled icon/assets | Pending clean-machine QA |

## Credits and license

This project is licensed under the MIT License; see [LICENSE](LICENSE). The project uses Python and third-party packages listed in `requirements.txt`. The engineering blueprint is the source of feature scope. The [Yier Bubu Pet](https://github.com/lesyhau/yier-bubu-pet) project is an engineering reference for desktop-pet mechanics, not a source of replacement art or cube-grid animation.
