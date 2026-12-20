# Timbales Router (v2.4 — UI 2.0)

**A real-time MIDI router in Python for orchestral playing on digital timpani.** It connects a **Korg MPS-10** and an **M-VAVE Chocolate Plus** footswitch to two instances of **Sforzando** through **loopMIDI** on Windows or **FluidSynth / ALSA MIDI** on Linux. It combines the responsive interface of UI 2.0 (scaling, full screen, icons, context help) with real-time `STEP` pedal steps, `TONIC` interval transposition, skin muting/dampening, clickable port selection with persistence, and adjustable pitch-bend range.

![Architecture Timbales Router](docs/architecture.svg)

> Other languages: [Français](timbales_router_fr(1).md)

## What's new in v2.4 (UI 2.0)
* **Real-time `STEP` pedal mode**: in `Demi-tons` (`STEP`) mode, the pedal (`CC 11`, `0` to `127`) adds up to `+7` steps (semitones or scale degrees) to the targeted drum's base note, shown live on the drum and in the gauge (e.g. `+3 crans`).
* **`TONIC` mode**: the **⇄ PAS / TONIQUE** button in the `NOTES` card (and `PC 4` on the Chocolate Plus) toggles between independent drum tuning (`PAS`) and moving both drums together while preserving their interval (`TONIQUE`).
* **Skin muting / dampening**: MPS-10 notes `61` (Left) and `63` (Right) — plus the **✋ Ét. G** and **✋ Ét. D** buttons — immediately cut resonance (`note_off` + `CC 123` *All Notes Off*) with a **✋ ÉTOUFFÉ** visual flash.
* **Ergonomics & Linux polish**:
  * **Clickable port selection & persistence**: left- or right-click the `OUT`, `MPS`, and `CHOC` chips at the top to pick a MIDI port (e.g. `FLUID Synth` on Linux or `Timbales` on Windows). Chosen filters are saved automatically in `state.json`.
  * **Adjustable pitch-bend range**: the **±2.0 st** button in the `PÉDALE` card cycles through `±2.0`, `±5.0`, `±7.0`, and `±12.0` semitones.

## Previous highlights (v2.3 — UI 2.0)
* Responsive layout (`4`, `2`, or `1` control columns), `F11` / `Esc` full screen, hover hints, status chips, and keyboard focus disabled on buttons so `Space` only triggers **PANIC**.

> **Note:** on-screen labels remain in French (e.g. `Sauver`, `Gamme`, `PANIC`). This guide gives the English meaning in brackets where needed.

## Contents
1. [Overview & architecture](#1-overview--architecture)
2. [Installation & launch (Windows & Linux)](#2-installation--launch-windows--linux)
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

`timbales_routeur_2_4.py` acts as an intelligent bridge between your physical controllers and your Sforzando or FluidSynth sound banks. It manages the pitch of the **left drum** and the **right drum**, applies tuning changes on the fly (by foot, pedal, or screen), guards against pitch-bend jumps, supports instant muting, and remembers your concert setlist and MIDI port filters.

```text
[ Korg MPS-10 ]         (Notes 60/62 hits, 61/63 mute + CC 11) ──┐
                                                                 ├──> [ timbales_routeur_2_4.py ] ──> [ loopMIDI / FluidSynth ]
[ M-VAVE Chocolate + ]  (Program Change PC 0 to 15)           ──┘                                     ├── Channel 1 (CH 1) -> Left
                                                                                                       └── Channel 2 (CH 2) -> Right
```

* **Left drum**: triggered by note `60` (mute: `61`), routed to **MIDI channel 1** (`LEFT_CH = 0`).
* **Right drum**: triggered by note `62` (mute: `63`), routed to **MIDI channel 2** (`RIGHT_CH = 1`).
* **Expression pedal**: `CC 11` (default), usable in **semitone/step (`STEP`)** or **fine pitch (`BEND`)** mode.
* **Monitored natural range**: MIDI notes `38` to `57` (shown in red outside it).

## 2. Installation & launch (Windows & Linux)

### Windows (Python 3.12 64-bit)
1. Install **Python 3.12 (64-bit)** from [python.org](https://www.python.org/downloads/windows/) (`tkinter` included).
2. Install MIDI dependencies:
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Open **loopMIDI** and create a virtual port named **`Timbales`**.
4. Configure two instances of **Sforzando** on channels `1` and `2`.

### Linux (ALSA / FluidSynth)
1. Install `python3-tk`, `python3-mido`, and `python3-rtmidi` (or via a `venv`).
2. Start **FluidSynth** (or your synth) so its MIDI port appears in ALSA/MIDI outputs.
3. Left- or right-click the **`OUT`** chip in the header to pick your output port; it is saved in `state.json`.

### Check detected MIDI ports
```powershell
py -3.12 timbales_routeur_2_4.py --list
```

### Quick launch (`run_timbales.bat`)
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_routeur_2_4.py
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
| **`[1]`** | **Header** | Title, clickable port chips (`OUT`, `MPS`, `CHOC`), `REC / REPLAY / PRÊT` chip, **? Aide**, **⛶ Plein écran**. | Left/right click on `OUT`/`MPS`/`CHOC` opens a port menu and saves the filter to `state.json`. |
| **`[2]`** | **♪ Morceau & phases** | Song and phase selection, `◀ ▶`, `Sauver`, `+ Phase`, `+ Titre`, `Renom.`, `Export`, `Import`. | Reads/writes `presets.json`. Changing phase resets bends and locks the pedal. |
| **`[3]`** | **Left & right drums** | Two animated drums (effective note, base note + step offset if active, bend, `✋ ÉTOUFFÉ` flash, pedal badge). | Receives notes `60/62` (hits) and `61/63` (mute) from **MPS-10**; sends to **CH 1** and **CH 2**. |
| **`[4]`** | **Harmonic interval** | Live gap between left and right (reflecting `STEP` pedal offset when unlocked). | Updated on every note or pedal change. |
| **`[5]`** | **Pedal gauge (`CC 11`)** | Physical position (`0` → `127`), active step offset (`+N crans`) or bend value, lock status. | Amber = locked, cyan = active. |
| **`[6]`** | **♪ Notes** | `⇄ PAS / TONIQUE`, `▼/▲ G`, `▼/▲ D`, `♪ Test G/D`, `✋ Ét. G/D`, `⟲ Reset`. | `✋ Ét. G/D` sends `note_off` + `CC 123` on the corresponding channel. |
| **`[7]`** | **♯ Gamme** | Scale (`♯`) and root (`♩ Ton`). | Constrains `G`/`D` steps and `STEP` pedal offsets. |
| **`[8]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `■ Stop`. | Records/replays hits, mutes, bends, `STEP` pedal offsets, and phases in `recordings/`. |
| **`[9]`** | **⇅ Pédale** | Target (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `±2.0 st` range cycler, `⚿ Déverr.`, `⚠ PANIC`. | Drives `pitchwheel`, `STEP` offsets, and `CC 123`. |
| **`[10]`** | **Footer** | Latest event, hover help (ⓘ), shortcut reminder. | Updated continuously. |

## 4. Responsive display & full screen

* **Base size**: `1100 × 760`; minimum size `640 × 720`.
* **Columns**: `≥ 1400 px` → 4 columns; `≥ 560 px` → 2 columns; `< 560 px` → 1 column.
* **Full screen**: `F11` or **⛶ Plein écran** to enter; `F11` or `Esc` to leave.

## 5. Detailed user guide

### A. Preparing and chaining a song (`[2]`)
* Use **`◀`** / **`▶`** or **`←`** / **`→`**; save with **`▣ Sauver`** or add with **`＋ Phase`**.

### B. Reading the state of the drums (`[1]`, `[3]`, `[4]`)
* **Red flash + `✋ ÉTOUFFÉ`**: muting triggered on that drum.
* **Cyan outline**: drum targeted by the pedal.
* **Amber flash**: hit velocity.

### C. Tuning, muting, and `TONIC` mode (`[6]`, `[7]`)
* **`⇄ PAS / TONIQUE`**: toggles independent tuning vs. locked interval transposition.
* **`✋ Ét. G` / `✋ Ét. D`**: dampens the corresponding drum immediately.

### D. Pedal, `STEP` offsets, and bend range (`[5]`, `[9]`)
* In **`♯ Demi-tons`**, moving the pedal (once unlocked) adds `0` to `+7` steps to the targeted drum and updates its preview live.
* **`±2.0 st`**: cycles between `±2.0`, `±5.0`, `±7.0`, and `±12.0` semitones.
* **`⚠ PANIC`**: cuts all notes, resets bends to `0`, and locks the pedal.

### E. Recording & replay (`[8]`)
* Records and replays `note_on`, `mute`, `bend`, `pedal_step`, and `phase` events.

### F. In-app help
* Hover any control for ⓘ hints, or click **`? Aide`**.

## 6. Command-line options (CLI)
* `--list`: lists MIDI inputs/outputs and exits.
* `--out`, `--mps`, `--choc`: optional overrides (otherwise loaded from `state.json`).
* `--no-gui`: console mode.

## 7. Hardware mapping (Chocolate Plus & MPS-10)
* `Note 60 / 62`: left / right hits.
* `Note 61 / 63`: mute left / right drum.
* `CC 11`: expression pedal.
* `PC 0–3`: presets A–D; `PC 4`: toggle `PAS` / `TONIQUE`; `PC 5`: `PANIC`; `PC 6–7`: pedal target L/R; `PC 8–11`: steps; `PC 12–13`: fine pitch L/R; `PC 14–15`: toggle / return to `STEP`.

## 8. Safety mechanisms (pedal & pitch bend)
1. **Deadzone**: `CC 11 <= 5` → `0`.
2. **Forced reset**: `Pitch Bend = 0`, `pedal_steps = 0`, and return to `STEP` on startup, reconnection, phase change, and `PANIC`.
3. **Pickup / soft takeover**: stays locked until the pedal returns to `0` (or is manually unlocked).

## 9. Keyboard shortcuts
| Key | Action |
| :--- | :--- |
| `Space` | **PANIC** |
| `←` / `→` | Previous / next phase |
| `F11` | Enter / leave full screen |
| `Esc` | Leave full screen |

## 10. Generated files & persistence
* `presets.json`, `state.json` (now also stores `bend_range`, `out_filter`, `mps_filter`, `choc_filter`), `recordings/session_<timestamp>.json`.

## 11. Hot-plug reconnection
Automatic monitoring every `1.5 s` using the configured filters (`out_filter`, `mps_filter`, `choc_filter`).

## 12. Quick troubleshooting
* **Linux / FluidSynth**: click the `OUT` chip to select your synth port; it persists in `state.json`.
* **Muting not firing from MPS-10**: verify secondary pads/rims send notes `61` and `63` (or update `MUTE_LEFT_NOTE` / `MUTE_RIGHT_NOTE`).
* **Bend feels too narrow or too wide**: click **`±2.0 st`** to match your synthesizer's pitch-bend range.
