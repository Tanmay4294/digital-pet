# Digital Cube Pet — Project Context & Persistent Rules

## 1. Project Overview & Source of Truth
- **Project Name:** Digital Cube Pet
- **Technology Stack:** Windows Desktop Companion using Python 3.11+, PySide6, psutil, pywin32, pycaw, pynput, watchdog, pyinstaller, pytest.
- **Primary Source of Truth:** Master Blueprint PDF (11 pages, Version 1.0, November 2026).
- **Core Concept:** An interactive desktop pet made of an individually animated procedural grid of cubes with custom colors, transformations, spring physics, and particle effects. It reacts dynamically to system telemetry (CPU, RAM, battery, network, audio, typing, active apps) and user interactions.
- **Originality & Vision:** The pet is a programmable grid of animated square particles (NOT a sprite sheet or GIF player). Never replace the cube grid animations or particle effects with sprite-based/GIF artwork.

---

## 2. Reference GitHub Repository
- **Repository:** https://github.com/lesyhau/yier-bubu-pet (C# / .NET 8 Windows Desktop Pet)
- **Role & Purpose:** Engineering reference for algorithms, window placement, taskbar tracking, drag mechanics, idle detection, battery states, timer handling, and Windows edge cases.
- **Guiding Principle:** **Our Blueprint defines WHAT we build. The GitHub repository helps us understand HOW to implement it efficiently.**
- **Rules of Use:**
  1. **Reference & Study:** When implementing a feature, interaction, or OS integration, examine `yier-bubu-pet` for proven logic, coordinate math, system event handling, and edge cases.
  2. **Adapt, Don't Copy:** Adapt concepts to Python 3.11+ and PySide6 idioms. Do not blindly copy or force .NET architectures into Python.
  3. **Preserve Our Original Vision:** Keep our procedural cube physics, 10 reusable effects (`wave`, `scatter`, `fall`, `assemble`, `dissolve`, `ripple`, `orbit`, `rain`, `burst`, `morph`), and 28 feature-to-effect contracts.
  4. **Strict Scope:** All 28 planned features and 5 settings from the Blueprint remain the definitive scope. AI chat and PDF handoff (features 29-30) are excluded.
  5. **Licensing & Attribution:** Respect MIT licensing and attribution requirements if adapting algorithms or code patterns.

---

## 3. Engineering Guidelines & Architectural Guardrails
1. **Thread Safety & Performance:**
   - GUI thread: `QTimer` at ~16 ms (~60 FPS) strictly for spring physics simulation and `paintEvent`.
   - Never block `paintEvent` or the GUI thread with disk I/O, network sockets, process scans, or audio loops. Use worker threads or slower background timers (1–10 s).
2. **State Machine & Priority Hierarchy:**
   - Precedence: `Fullscreen Hide` > `DND Suppression` > `Critical Battery` (<5%) > `CPU Panic` (>=90%) > `Charging` > `Offline` > `Reminders` > `Music / Typing / App Context` > `Sleep` (>=300s idle) > `Walk / Idle`.
   - Cooldowns, hysteresis, and an event queue prevent state flapping.
3. **Privacy First:**
   - Typing integration: Count keypress timestamps in a rolling deque; NEVER record, log, or transmit keystrokes, window titles, or content.
4. **Data Persistence:**
   - Atomic JSON writes to `%APPDATA%\CubePet\settings.json`. Never write user data into Program Files or repo root.
5. **Execution Order & Version Control:**
   - Work phase-by-phase and task-by-task as directed by the user. Do not jump ahead or remove planned features.
   - Automatically commit and push all code changes to GitHub repository (`Tanmay4294/digital-pet`, branch `main`) after completing each task/verification.
