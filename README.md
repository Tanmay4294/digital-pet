# Digital Cube Pet

A Windows desktop companion made from a procedurally animated grid of cubes. It lives above the desktop, walks along the work area, and responds to system state and user interactions.

![Digital Cube Pet screenshot](assets/live_verification.png)


## Features

| Feature | What it does |
| --- | --- |
| Idle and walking | Blinks, glances around, and alternates 4–9 second walks with short pauses. A cube-column hop wave reverses when direction changes. |
| Keep still | Pauses automatic walking. Disabling it resumes walking. |
| Drag and click | Dragging creates a spring trail and landing squash. Clicking makes the pet jump and sends pink hearts outward. |
| Feed and play | Feeding reduces hunger, improves mood, and animates food cubes. Play improves mood and uses energy. |
| Mood and growth | Tracks mood, hunger, energy, XP, and level. Hunger dims belly cubes. Growth adds cube-built accessories such as an antenna and crown. |
| Sleep | After five idle minutes, morphs into a breathing loaf with closed eyes and floating Z cubes. Waking rebuilds the pet, including while music plays. |
| CPU and memory | CPU heat turns amber, CPU panic turns red and shakes, and extreme spikes scatter cubes. High RAM slows the gait and adds a parcel-shaped load. |
| Battery and charging | Low charge sheds cubes and warns; critical charge flashes red. Charging fills green and displays lightning. Music keeps its rainbow dance during normal charging. |
| Internet, downloads, USB | Offline state shows a flickering signal and question mark. Reconnection rebuilds signal arcs. Completed downloads show a parcel and confetti. USB changes show a purple connector. |
| Music | Optional system loopback drives rainbow columns, beat-level vibration, and left-to-right dancing. Playback stop ends the animation. |
| Typing | Optional key-rate monitoring triggers light-blue ripples. Key identity and content are discarded. |
| Timer and reminders | A configurable focus timer shows an orbiting countdown ring and a strong finish reaction. Active-time break, water, and eye reminders include stretch and splash effects. |
| Time and deadlines | Time of day changes the palette. Late-night behavior includes a moon, yawns, and falling stars. Deadline signs communicate urgency and days remaining. |
| Active app | Selected app categories add laptop, globe, or headphones props. Window titles are not read. |
| Window sitting | Sits and walks on a restored foreground window edge, with DPI-aware placement. Falls to the taskbar when the window closes or minimizes. |
| Speech and events | Dynamic pixel-border speech bubbles and occasional coin, butterfly, or standing-nap events. |
| Settings and tray | Right-click and tray menus include Feed, Play, Timer, Settings, pause, show/hide, Restart, and Quit. Settings include size, speed, timer, startup, reminders, privacy controls, Keep still, and window sitting. |
| Persistence | Saves pet needs, XP, level, and preferences in the user settings directory. |

## Screenshots

Representative frames rendered by the pet itself. The music panel shows one frame of its beat-driven animation.

![Pet feature gallery showing walking, music, charging, sleep, CPU alert, and offline states](assets/feature-gallery.png)

## Privacy

Typing monitoring is optional and stores no key content. Audio monitoring processes short-lived samples from the default output and discards them after calculating the level. Neither typed content nor audio is stored or transmitted. Active-window sitting reads window visibility, style, and rectangle only, not its title.

## Known limitations

- Window sitting is **sit only**. A separate always-on-top window cannot truly peek from behind another window.
- Music level reactions require loopback capture. If it is unavailable, session presence can detect playback without level animation.
- Battery, multi-monitor, sleep/resume, USB/download, and clean-machine behavior still need interactive Windows QA.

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
