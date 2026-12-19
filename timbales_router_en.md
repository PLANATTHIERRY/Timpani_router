# Timbales Router (v2.1 — UI 1.0)

**Real-time MIDI router in Python for orchestral digital timbales.** It connects a **Korg MPS-10** and an **M-VAVE Chocolate Plus** footswitch to two **Sforzando** instances via **loopMIDI** on Windows, combining **v2.1** features (song/phase presets, state persistence, hot-plug reconnect, scales, pitch-bend safety, record/replay) with the clean dark **v1.0** UI (two animated drum circles and a pedal meter).

> Other languages: [Français](README.md) · [Español](README.es.md)

## Table of Contents
1. [Overview & Architecture](#1-overview--architecture)
2. [Installation & Launch (Windows)](#2-installation--launch-windows)
3. [UI Reference (Screen Zones)](#3-ui-reference-screen-zones)
4. [Detailed Usage Guide](#4-detailed-usage-guide)
5. [CLI Options](#5-cli-options)
6. [Hardware Mapping (Chocolate Plus & MPS-10)](#6-hardware-mapping-chocolate-plus--mps-10)
7. [Safety Mechanisms (Pedal & Pitch Bend)](#7-safety-mechanisms-pedal--pitch-bend)
8. [Keyboard Shortcuts](#8-keyboard-shortcuts)
9. [Generated Files & Persistence](#9-generated-files--persistence)
10. [Hot-Plug Reconnection](#10-hot-plug-reconnection)
11. [Troubleshooting](#11-troubleshooting)

## 1. Overview & Architecture

`timbales_router.py` bridges your hardware controllers and Sforzando instances. It independently manages **left** and **right** drum pitches, applies tuning changes on the fly, prevents sudden pitch-bend jumps from springless expression pedals, and stores your concert setlist.

```text
[ Korg MPS-10 ]         (Notes 60 / 62 + Pedal CC 11) ──┐
                                                         ├──> [ timbales_router.py ] ──> [ loopMIDI: "Timbales" ]
[ M-VAVE Chocolate + ]  (Program Change PC 0–15)       ──┘                                 ├── Channel 1 (CH 1) -> Sforzando Left
                                                                                           └── Channel 2 (CH 2) -> Sforzando Right
```

* **Left Drum**: triggered by MPS-10 note `60`, routed to **MIDI Channel 1** (`LEFT_CH = 0`).
* **Right Drum**: triggered by MPS-10 note `62`, routed to **MIDI Channel 2** (`RIGHT_CH = 1`).
* **Expression Pedal**: `CC 11` (default), usable in **Semitones (`STEP`)** or **Fine Pitch (`BEND`)** mode.
* **Natural Range Indicator**: MIDI notes `38` to `57` (highlighted in red outside this range).

## 2. Installation & Launch (Windows)

### Why Python 3.12 (64-bit)?
On Windows, installing `python-rtmidi` may attempt a C++ build under Python 3.13+. **Python 3.12 (64-bit)** provides prebuilt wheels.

### Setup Steps
1. Install **Python 3.12 (64-bit)** from [python.org](https://www.python.org/downloads/windows/).
2. Install MIDI dependencies:
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Open **loopMIDI** and create a virtual port named **`Timbales`**.
4. Configure two **Sforzando** instances listening to `Timbales` on **Channel 1** (Left) and **Channel 2** (Right).

### List MIDI Ports
```powershell
py -3.12 timbales_router.py --list
```

### Quick Launcher (`run_timbales.bat`)
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_router.py
if errorlevel 1 (
    echo.
    echo Router exited with an error.
    pause
)
```

## 3. UI Reference (Screen Zones)

| Zone | Name | Primary Role | MIDI / State Relations |
| :--- | :--- | :--- | :--- |
| **`[1]`** | **Presets & Setlist Bar** | Song/phase selection, editing, JSON import/export. | Reads/writes `presets.json`. Resets bend & locks pedal on change. |
| **`[2]`** | **Left & Right Drums** | Animated drum circles (note name, MIDI note, active bend, pedal badge). | Receives `60/62` from **MPS-10**; sends to **Sforzando 1/2**. |
| **`[3]`** | **Harmonic Interval** | Shows pitch distance between left and right (e.g., `+7 semitones · 5th`). | Updated dynamically on note or `STEP` pedal changes. |
| **`[4]`** | **Pedal Meter (`CC 11`)** | Physical pedal bar, target, and lock status. | Receives `CC 11`; applies deadzone and pickup lock. |
| **`[5]`** | **Step Tuning & Test** | `G −/+`, `D −/+`, `Test G`, `Test D`, `Reset`. | Sends test hits (velocity `100`) to `Timbales`. |
| **`[6]`** | **Scale & Recorder** | Scale/root selector, `Rec`, `Replay`, `Stop`, `F11`. | Constrains `G/D` steps; records/replays `recordings/`. |
| **`[7]`** | **Pedal & Safety Controls** | Target (`Off`, `→ Left`, `→ Right`), mode (`Semitones`, `Fine pitch`), `Unlock`, `PANIC`. | Sends `pitchwheel` and `CC 123` (*All Notes Off*). |
| **`[8]`** | **Status & Hot-Plug Bar** | Top-right: `OUT / MPS / CHOC`. Bottom: latest event. | Polled every `1.5 s` by the hot-plug thread. |

## 4. Detailed Usage Guide
* **Setlist (`[1]`)**: use dropdowns or `◀` / `▶` (`←` / `→`). Edit with `+Title`, `+Phase`, `Save`, `Rename`, `Exp`, `Imp`.
* **Drums (`[2]`, `[3]`)**: cyan ring = pedal target; amber flash = velocity; red = out of range (`< 38` or `> 57`).
* **Tuning & Scales (`[5]`, `[6]`)**: step notes within the selected scale/root, test with `Test G/D`, reset with `Reset`.
* **Pedal Safety (`[4]`, `[7]`)**: if `LOCKED (→0)`, return pedal to `0` or click `Unlock`.
* **Capture (`[6]`)**: `Rec` saves `recordings/session_<timestamp>.json`; `Replay` / `Stop` plays it back.

## 5. CLI Options
* `--list`, `--out` (`Timbales`), `--mps` (`MPS`), `--choc` (`SINCO` or `none`), `--no-gui`.

## 6. Hardware Mapping (Chocolate Plus & MPS-10)
* `Note 60 / 62`: Left/Right hits; `CC 11`: expression pedal; `PC 0–3`: quick presets; `PC 4–7`: long presses; `PC 8–11`: steps; `PC 12–13`: combos E/F (`BEND` L/R); `PC 14–15`: toggle / `STEP`.

## 7. Safety Mechanisms (Pedal & Pitch Bend)
1. **Deadzone**: `CC 11 <= 5` → `0`.
2. **Forced Reset**: `Pitch Bend = 0` and `STEP` on startup, reconnect, phase change, and `PANIC`.
3. **Pickup / Soft Takeover**: locked until pedal returns to `0`.

## 8. Keyboard Shortcuts
* `Space`: **PANIC** · `←` / `→`: Prev/Next Phase · `F11`: Fullscreen.

## 9. Generated Files & Persistence
* `presets.json`, `state.json`, `recordings/session_<timestamp>.json`.

## 10. Hot-Plug Reconnection
Automatic `1.5 s` polling for `Timbales`, `MPS-10`, and `SINCO`.

## 11. Troubleshooting
* Confirm `py -3.12` (64-bit), `loopMIDI` port `Timbales`, Sforzando channels 1/2, and pedal lock status.