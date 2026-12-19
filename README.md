# Timbales Router (v2.3 — UI 2.0)

**A real-time MIDI router in Python for orchestral playing on digital timpani.** It connects a **Korg MPS-10** and an **M-VAVE Chocolate Plus** footswitch to two instances of **Sforzando** through **loopMIDI** on Windows. It combines the advanced features of v2.1 (per-song/phase presets, state saving, hot-plug reconnection, scales, pitch-bend safety, recording/replay) with the dark, uncluttered look of v1.0, which is now **responsive** (UI 2.0): automatic scaling, a comfortable full-screen mode, icons and context help.

> Other languages: [Français](timbales_router_fr.md)

## What's new in v2.3 (UI 2.0)
* **Responsive interface**: fonts, buttons and drums adapt to the window size; buttons wrap onto a new line instead of overflowing; the control panels rearrange into 4, 2 or 1 columns.
* **Full screen**: `F11` (or the **⛶ Plein écran** button) to enter, `Esc` to leave. Everything scales up proportionally, which is ideal on stage.
* **Icons** on every button and panel title.
* **Context help**: hovering over a button shows its purpose at the bottom of the window; the **? Aide** button opens a summary.
* **Status chips** at the top: `OUT` / `MPS` / `CHOC` ports (green = connected, red = missing) and `REC` / `REPLAY` / `PRÊT` (ready) state.
* **Clearer pedal gauge**: marks at `0`, the midpoint and `127`; amber while the pedal is locked, blue otherwise.
* **Red `Rec` button** while recording.
* **Fix**: buttons no longer take keyboard focus, so the `Space` bar only triggers **PANIC**.
* The MIDI engine (routing, presets, pedal safety) is unchanged from v2.1.

> **Note:** the on-screen labels remain in French (e.g. `Sauver`, `Gamme`, `PANIC`). This guide gives the English meaning in brackets where needed.

## Contents
1. [Overview & architecture](#1-overview--architecture)
2. [Installation & launch (Windows)](#2-installation--launch-windows)
3. [Interface reference (screen areas)](#3-interface-reference-screen-areas)
4. [Responsive display & full screen](#4-responsive-display--full-screen)
5. [Detailed user guide](#5-detailed-user-guide)
6. [Command-line options (CLI)](#6-command-line-options-cli)
7. [Hardware mapping (Chocolate Plus & MPS-10)](#7-hardware-mapping-chocolate-plus--mps-10)
8. [Safety mechanisms (pedal & pitch bend)](#8-safety-mechanisms-pedal--pitch-bend)
9. [Keyboard shortcuts](#9-keyboard-shortcuts)
10. [Generated files & persistence](#10-generated-files--persistence)
11. [Hot-plug reconnection](#11-hot-plug-reconnection)
12. [Quick troubleshooting](#12-quick-troubleshooting)

## 1. Overview & architecture

`timbales_routeur_2_3.py` acts as an intelligent bridge between your physical controllers and your Sforzando sound banks. It manages the pitch of the **left drum** and the **right drum** separately, applies tuning changes on the fly (by foot or from the screen), guards against pitch-bend jumps caused by a pedal without a spring, and remembers your concert setlist.

```text
[ Korg MPS-10 ]         (Notes 60 / 62 + Pedal CC 11) ──┐
                                                        ├──> [ timbales_routeur_2_3.py ] ──> [ loopMIDI: "Timbales" ]
[ M-VAVE Chocolate + ]  (Program Change PC 0 to 15)   ──┘                                     ├── Channel 1 (CH 1) -> Sforzando Left
                                                                                              └── Channel 2 (CH 2) -> Sforzando Right
```

* **Left drum**: triggered by note `60` from the MPS-10, routed to **MIDI channel 1** (`LEFT_CH = 0`).
* **Right drum**: triggered by note `62` from the MPS-10, routed to **MIDI channel 2** (`RIGHT_CH = 1`).
* **Expression pedal**: `CC 11` (default), usable in **semitone (`STEP`)** or **fine pitch (`BEND`)** mode.
* **Monitored natural range**: MIDI notes `38` to `57` (shown in red outside it).

## 2. Installation & launch (Windows)

### Why Python 3.12 (64-bit)?
On Windows, installing `python-rtmidi` may try to compile C++ code (`meson` / Visual Studio Build Tools) under Python 3.13+. Using **Python 3.12 (64-bit)** lets you install the precompiled binaries (wheels) directly.

### Installation steps
1. Install **Python 3.12 (64-bit)** from [python.org](https://www.python.org/downloads/windows/) (`tkinter` is included by default).
2. Install the MIDI dependencies:
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Install and open **loopMIDI**, then create a virtual port named **`Timbales`**.
4. Set up two instances of **Sforzando**:
   * **Left instance**: MIDI input `Timbales`, **channel 1**.
   * **Right instance**: MIDI input `Timbales`, **channel 2**.

### Check the detected MIDI ports
```powershell
py -3.12 timbales_routeur_2_3.py --list
```

### Quick launch (`run_timbales.bat`)
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_routeur_2_3.py
if errorlevel 1 (
    echo.
    echo The router stopped with an error.
    pause
)
```

## 3. Interface reference (screen areas)

From top to bottom:

| Area | Name | Main purpose | MIDI relationship / state |
| :--- | :--- | :--- | :--- |
| **`[1]`** | **Header** | Title, status chips (`OUT`, `MPS`, `CHOC`, `REC / REPLAY / PRÊT`), **? Aide** (Help) and **⛶ Plein écran** (Full screen) buttons. | Chips refreshed by the hot-plug thread (every `1.5 s`) and by the recording state. |
| **`[2]`** | **♪ Morceau & phases** (Song & phases) | Song and phase selection, `◀ ▶`, `Sauver` (Save), `+ Phase`, `+ Titre` (New song), `Renom.` (Rename), `Export`, `Import`. | Reads/writes `presets.json`. Every change triggers a bend reset and a pedal lock. |
| **`[3]`** | **Left & right drums** | Two animated circular drums (note name, MIDI note, active bend, pedal badge). | Receives notes `60/62` from the **MPS-10** and flashes according to velocity. Sends to **Sforzando 1 (CH 1)** and **2 (CH 2)**. |
| **`[4]`** | **Harmonic interval** | Exact gap between left and right, in the centre (e.g. `+7 demi-tons · 5te`, i.e. +7 semitones, perfect fifth). | Calculated on every note change or `STEP` pedal movement. |
| **`[5]`** | **Pedal gauge (`CC 11`)** | Physical pedal position (`0` → `127`, midpoint mark), target and lock state. | Receives `CC 11`; goes through the *deadzone* and the *pickup* lock. Amber = locked, blue = active. |
| **`[6]`** | **♪ Notes** | `▼ G`, `▲ G`, `▼ D`, `▲ D`, `♪ Test G`, `♪ Test D`, `⟲ Reset`. | Sends test hits (velocity `100`) to `Timbales`. |
| **`[7]`** | **♯ Gamme** (Scale) | Scale (`♯`) and root note (`♩ Ton`), cycled with a click. | Constrains the `G` / `D` steps. |
| **`[8]`** | **● Enregistrement** (Recording) | `● Rec`, `▶ Replay`, `■ Stop`. | Records to / replays from `recordings/`. |
| **`[9]`** | **⇅ Pédale** (Pedal) | Target (`⊘ Coupée` off, `◀ Gauche` left, `Droite ▶` right), mode (`♯ Demi-tons` semitones, `∿ Pitch fin` fine pitch), `⚿ Déverr.` (Unlock), `⚠ PANIC`. | Drives `pitchwheel` and `CC 123` (*All Notes Off*) messages. |
| **`[10]`** | **Footer** | Latest system event, hover help (ⓘ), shortcut reminder. | Updated continuously. |

## 4. Responsive display & full screen

* **Base size**: `1100 × 760`; minimum size `640 × 720`.
* **Scaling**: fonts and button padding follow the smaller of the width/height ratios relative to the base size (factor from `0.85` to `1.8`). The drums are redrawn every time the window is resized.
* **Control panel columns** (`Notes`, `Gamme`, `Enregistrement`, `Pédale`):

| Window width | Layout |
| :--- | :--- |
| `≥ 1400 px` | 4 columns |
| `≥ 560 px` | 2 columns |
| `< 560 px` | 1 column |

* **Wrapping**: within each panel, buttons move to the next line when space runs out. Labels (`Cible`, `Mode`, `Morceau`, `Phase`) stay attached to the control that follows them.
* **Full screen**: `F11` or **⛶ Plein écran** to enter; `F11` or `Esc` to leave.
* **Font**: `Segoe UI`; the icons are basic-plane Unicode symbols (no colour emoji), compatible with the Tcl/Tk versions shipped with Python 3.12.

## 5. Detailed user guide

### A. Preparing and chaining a song (`[2]`)
* **Select / chain**: drop-down lists or the **`◀`** / **`▶`** buttons (**`←`** / **`→`** arrow keys).
* **Edit**: **`＋ Phase`**, **`♪ Titre`**, **`▣ Sauver`**, **`✎ Renom.`**, **`⇧ Export`**, **`⇩ Import`**.
  * `Sauver` writes the current notes into the current phase; `+ Phase` creates a new phase.
  * `Import` merges the songs from the JSON file into the existing setlist.

### B. Reading the state of the drums (`[1]`, `[3]`, `[4]`)
* **Green / red chip**: MIDI port connected / missing.
* **Cyan outline**: drum targeted by the pedal.
* **Amber flash**: intensity proportional to velocity.
* **Red note**: outside the range (`< 38` or `> 57`).

### C. Tuning, testing and using scales (`[6]`, `[7]`)
* **`▼ G` / `▲ G` / `▼ D` / `▲ D`**: step adjustment (chromatic, or constrained by the scale/root).
* **`♪ Test G` / `♪ Test D`**: test trigger (velocity `100`).
* **`⟲ Reset`**: back to the default tuning (`Sib2` / `Fa3`, i.e. B♭2 / F3).
* **Scale / root**: each click moves to the next value.

### D. Pedal & bend safety (`[5]`, `[9]`)
* Targets: **`⊘ Coupée`**, **`◀ Gauche`**, **`Droite ▶`**.
* Modes: **`♯ Demi-tons`** (`STEP`) or **`∿ Pitch fin`** (`BEND`).
* If the gauge is amber and reads **`VERROUILLÉE`** (locked): bring the pedal back to `0`, or click **`⚿ Déverr.`**.
* **`⚠ PANIC`**: silences all notes and resets the bends to `0`.

### E. Recording & replay (`[8]`)
* **`● Rec`**: starts/stops recording (`recordings/session_<timestamp>.json`); the button turns red and the `● REC` chip flashes.
* **`▶ Replay`**: pick a session, then play it; **`■ Stop`** interrupts it.

### F. Getting help inside the application
* Hover over a button: its purpose appears at the bottom (ⓘ).
* **`? Aide`**: shortcuts and the purpose of each area.

## 6. Command-line options (CLI)
* `--list`: lists the MIDI ports and exits.
* `--out` (default `Timbales`), `--mps` (default `MPS`), `--choc` (default `SINCO`, or `none`).
* `--no-gui`: console mode.

## 7. Hardware mapping (Chocolate Plus & MPS-10)
* `Note 60 / 62`: left / right hits.
* `CC 11`: expression pedal.
* `PC 0–3`: quick presets A–D; `PC 4–7`: long presses; `PC 8–11`: G/D steps; `PC 12–13`: E/F combos (`BEND` G/D); `PC 14–15`: toggle / return to `STEP`.

## 8. Safety mechanisms (pedal & pitch bend)
1. **Deadzone**: `CC 11 <= 5` → `0`.
2. **Forced reset**: `Pitch Bend = 0` and return to `STEP` at start-up, on reconnection, on phase change and on `PANIC`.
3. **Pickup / soft takeover**: stays locked until the pedal has returned to `0`.

## 9. Keyboard shortcuts
| Key | Action |
| :--- | :--- |
| `Space` | **PANIC** |
| `←` / `→` | Previous / next phase |
| `F11` | Enter / leave full screen |
| `Esc` | Leave full screen |

## 10. Generated files & persistence
* `presets.json`, `state.json`, `recordings/session_<timestamp>.json`.

## 11. Hot-plug reconnection
Automatic monitoring every `1.5 s` for `Timbales`, `MPS-10` and `SINCO`. The `OUT` / `MPS` / `CHOC` chips turn green as soon as a device reconnects.

## 12. Quick troubleshooting
* Check `py -3.12` (64-bit), `loopMIDI` open on `Timbales`, channels 1/2 in Sforzando, and the `VERROUILLÉE` (locked) state.
* Red chip: the corresponding port is not detected; run `--list` to compare the names.
* An icon appears as a square: the system font lacks that symbol; operation is not affected.
* Interface too large or too small: resize the window (or press `F11`); the scale is recalculated automatically.
