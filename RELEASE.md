# Windows release checklist

## Automated build

The `Windows QA and build` workflow installs the pinned dependencies, runs `python -m pytest -q`, builds `CubePet.spec`, and uploads the full `CubePet-Windows-x64` onedir folder plus the demo screenshot. Download the complete bundle artifact; do not separate `CubePet.exe` from `_internal`.

## Manual release gate

Before creating a GitHub release:

1. Download and extract the onedir artifact on a second Windows machine with no Python installation.
2. Launch `CubePet.exe`; check the tray icon, show/hide, pause, DND, Settings, restart, and Quit.
3. Verify per-user autostart after sign-out/reboot and confirm disabling it removes the startup entry.
4. Run the scenario matrix in README.md, including multi-monitor, scaling, sleep/resume, battery, network, USB/download, fullscreen, typing off, and audio-session cases.
5. At 150% scaling, enable window sitting. Check foot alignment and walking on a restored window, then minimize, close, and move the supporting window. Confirm the pet falls to the taskbar in each case. Exercise Restart Pet from both a source launch and the extracted executable.
6. Record the Windows version, machine, DPI, test results, and known limitations in the release notes.
7. Attach a zip of the entire `dist\CubePet` directory, `assets/live_verification.png`, and the release notes.

Do not mark a scenario complete based on CI: CI covers automated tests and a build only, not the clean-machine or interactive matrix.
