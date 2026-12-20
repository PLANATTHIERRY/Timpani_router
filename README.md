# Timbales Router (v2.13 — UI 2.0, Dual Output)

**Real-time Python MIDI router for orchestral digital timpani.** Connects a **Korg MPS-10** and an **M-VAVE Chocolate Plus (SINCO)** footswitch to **two independent Sforzando instances** via two **loopMIDI** virtual cables (`TimbalesLo` and `TimbalesHi`) on Windows (or two MIDI output ports on Linux).

> Other languages: [Français](timbales_router_fr.md)

## What's new in v2.10 (Dual Output)
* **Dedicated dual MIDI output (`TimbalesLo` / `TimbalesHi`)**: one virtual cable per drum (`G·LO` channel `1`, `D·HI` channel `2`) to completely isolate *pitch bend* between two standalone Sforzando instances.
* **Harmonization & interval lock (`harmony_rule` / `lock_interval`)**: interval rules (`Libre`, `Unisson`, `3ce min/maj`, `4te`, `5te`, `6te`, `Octave`, `3ce/5te gamme`) plus a **🔒 Écart LOCK / 🔓 Écart libre** toggle to keep or disarm the chosen interval across `A/B/C/D` steps and `STEP` pedal offsets.
* **Optional glissando in `PAS` mode (`∿ Gliss PAS`)**: when a drum is ringing and you change its pitch in `PAS` mode, a smooth *pitchwheel* glide transitions toward the new note (within `±bend_range`).
* **Configurable note duration & `∞` sustain (`⏱ Durée`)**: cycles through `0.5s`, `1.0s`, `2.0s`, `4.0s`, `8.0s`, or `∞ Ét.` (held until muted via `61`/`63`, retriggered, or `PANIC`).
* **Standard MIDI export (`.MID`)**: automatic asynchronous export on stopping `● Rec` (`AUTO .MID`) plus manual export (`⇩ .MID`) from recorded JSON sessions.

## Contents
1. [Architecture & routing](#1-architecture--routing)
2. [Installation & launch (Windows)](#2-installation--launch-windows)
3. [Interface reference](#3-interface-reference)
4. [Command-line options (CLI)](#4-command-line-options-cli)
5. [Hardware mapping (MPS-10 & Chocolate Plus)](#5-hardware-mapping-mps-10--chocolate-plus)
6. [Safety, shortcuts & persistence](#6-safety-shortcuts--persistence)

## 1. Architecture & routing

```text
[ Korg MPS-10 ]         (Notes 60/62 hits, 61/63 mute)   ──┐
                                                           ├──> [ timbales_routeur_2_10_dual.py ]
[ M-VAVE Chocolate + ]  (PC 0 to 15 + CC 11 pedal)       ──┘       ├── TimbalesLo (CH 1) -> Sforzando #1 (Left)
                                                                   └── TimbalesHi (CH 2) -> Sforzando #2 (Right)
```

* **Left drum**: hit note `60` (mute: `61`), **MIDI channel 1** (`LEFT_CH = 0`), output `TimbalesLo`.
* **Right drum**: hit note `62` (mute: `63`), **MIDI channel 2** (`RIGHT_CH = 1`), output `TimbalesHi`.
* **Expression pedal**: `CC 11` (`STEP` offsets `0..+7` or `BEND` fine pitch `±2.0 / 5.0 / 7.0 / 12.0 st`).
* **Monitored range**: MIDI notes `38` to `57` (highlighted in red outside it).

## 2. Installation & launch (Windows)

1. Install **Python 3.12 (64-bit)** (`tkinter` included).
2. Install dependencies:
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Open **loopMIDI** and create two virtual ports: **`TimbalesLo`** and **`TimbalesHi`**.
4. Open two instances of **Sforzando**: assign **`TimbalesLo`** to the first (left) and **`TimbalesHi`** to the second (right).
5. Verify detected ports:
   ```powershell
   py -3.12 timbales_routeur_2_10_dual.py --list
   ```

## 3. Interface reference

| Area | Name | Main purpose |
| :--- | :--- | :--- |
| **`[1]`** | **Header** | Clickable port chips **`G·LO`**, **`D·HI`**, **`MPS`**, **`CHOC`**, `REC / REPLAY / PRÊT` badge, `? Aide`, `⛶ Plein écran`. |
| **`[2]`** | **♪ Morceau & phases** | Song/phase selector, `◀ ▶`, `▣ Sauver`, `＋ Phase`, `♪ Titre`, `✎ Renom.`, `⇧ Export`, `⇩ Import`. |
| **`[3]`** | **Left & right drums** | Animated drums (effective note, `+N crans`, `bend`, `✋ ÉTOUFFÉ` flash, pedal badge). |
| **`[4]`** | **Pedal gauge (`CC 11`)** | `0..127` position, active `STEP` offset or `BEND` value, lock status. |
| **`[5]`** | **♪ Notes** | `⇄ PAS / TONIQUE`, `▼/▲ G/D`, **`∿ Gliss PAS`**, **`⏱ Durée`**, `♪ Test G/D`, `✋ Ét. G/D`, `⟲ Reset`. |
| **`[6]`** | **♯ Gamme** | Scale (`♯`), root (`♩ Ton`), harmonization rule (`⌘`), **`🔒 Écart LOCK / 🔓 Écart libre`**. |
| **`[7]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `⇩ .MID`, `AUTO .MID`, `■ Stop`. |
| **`[8]`** | **⇅ Pédale** | Target (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `±2.0 st`, `⚿ Déverr.`, `⚠ PANIC`. |

## 4. Command-line options (CLI)
* `--list`: lists MIDI inputs/outputs and exits.
* `--lo` / `--hi`: left/right output port filters (default: `TimbalesLo` / `TimbalesHi`).
* `--mps` / `--choc`: hardware input port filters.
* `--no-gui`: console mode.

## 5. Hardware mapping (MPS-10 & Chocolate Plus)
* `Note 60 / 62`: left / right hits.
* `Note 61 / 63`: mute left / right drum (`note_off` + `CC 123`).
* `CC 11`: expression pedal.
* `PC 0–3`: presets A–D (or steps depending on mode); `PC 4`: toggle `PAS` / `TONIQUE`; `PC 5`: `Reset`; `PC 6–7`: pedal target L/R; `PC 8–11`: R/L steps; `PC 12–13`: fine pitch L/R; `PC 14`: toggle `STEP`/`BEND`; `PC 15`: return to `STEP`.

## 6. Safety, shortcuts & persistence
* **Safety**: `CC 11 <= 5` deadzone → `0`, forced bend reset on startup/phase change/`PANIC`, optional *pickup* lock until pedal returns to `0`.
* **Shortcuts**: `Space` (**PANIC**), `←` / `→` (phases), `F11` / `Esc` (full screen).
* **Persistence**: `presets.json`, `state.json` (`out_lo_filter`, `out_hi_filter`, `harmony_rule`, `lock_interval`, `glide_on_step`, `note_len`, `note_sustain`, `auto_export_mid`, etc.), `recordings/session_<timestamp>.json` and `.mid`.
