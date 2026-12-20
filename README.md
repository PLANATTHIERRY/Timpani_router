# Timbales Router (v2.16 — UI 2.0, Dual Output)

**Real-time Python MIDI router for orchestral digital timpani.** Connects a **Korg MPS-10** and an **M-VAVE Chocolate Plus (SINCO)** footswitch to **two independent Sforzando instances** via two **loopMIDI** virtual cables (`TimbalesLo` and `TimbalesHi`) on Windows (or two MIDI output ports on Linux).

> Other languages: [Français](timbales_router_fr.md)

## What's new (v2.14–v2.16 / UI 2.0)
* **Reference tuning & RPN support (`ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`)**: cycles `440`, `442`, `443`, `415 Hz`, toggle between MIDI output and visual reference only, and sends tuning via **RPN 1/2** (coarse/fine) to preserve full *pitch bend* travel (with optional *pitch bend* fallback and per-phase `ref_tuning_hz` persistence).
* **Per-drum gain & velocity resonance compensation (`gain_left`, `gain_right`, `vel_resonance_comp`)**: adjusts velocity gain (`0.5×` to `1.5×`, `0.1×` step) and scales note duration by velocity (`0.65×` pp → `1.35×` ff, bypassed on fast rolls `< 0.18s`).
* **Explicit note-off tracking (`sounding`)**: tracks actively sounding notes per drum so mutes and `∞` sustain release cleanly, paired with `CC 120` / `CC 123` on `PANIC`.
* **Session metadata & self-contained `.MID` export**: JSON recordings store `meta` (`bend_range`, `tuning_semi`, `tuning_rpn`, `ref_tuning_hz`); `.MID` exports embed RPN bend range and tuning on each track.
* **Reorganized UI cards**: added **⚖ Équilibre & Diapason** and **⚡ Actions** (tests, mutes, `Reset`, `PANIC`), plus a tuning chip in the header.
* **Carried over from v2.10+**: dual `TimbalesLo` / `TimbalesHi` output, harmonization & `🔒 Écart LOCK`, `∿ Gliss PAS`, `⏱ Durée` (`0.5s`..`8.0s` or `∞ Ét.`), automatic (`AUTO .MID`) and manual (`⇩ .MID`) MIDI export.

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
                                                           ├──> [ timbales_routeur_2_16.py ]
[ M-VAVE Chocolate + ]  (PC 0 to 15 + CC 11 pedal)       ──┘       ├── TimbalesLo (CH 1) -> Sforzando #1 (Left)
                                                                   └── TimbalesHi (CH 2) -> Sforzando #2 (Right)
```

* **Left drum**: hit note `60` (mute: `61`), **MIDI channel 1** (`LEFT_CH = 0`), output `TimbalesLo`.
* **Right drum**: hit note `62` (mute: `63`), **MIDI channel 2** (`RIGHT_CH = 1`), output `TimbalesHi`.
* **Expression pedal**: `CC 11` (`STEP` offsets `0..+7` in scale or `BEND` fine pitch `±2.0 / 5.0 / 7.0 / 12.0 st`).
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
   py -3.12 timbales_routeur_2_16.py --list
   ```

## 3. Interface reference

| Area | Name | Main purpose |
| :--- | :--- | :--- |
| **`[1]`** | **Header** | Clickable port chips **`G·LO`**, **`D·HI`**, **`MPS`**, **`CHOC`**, tuning chip `A=... Hz`, `REC / REPLAY / PRÊT` badge, `? Aide`, `⛶ Plein écran`. |
| **`[2]`** | **♪ Morceau & phases** | Song/phase selector, `◀ ▶`, `▣ Sauver`, `＋ Phase`, `♪ Titre`, `✎ Renom.`, `⇧ Export`, `⇩ Import`. |
| **`[3]`** | **Left & right drums** | Animated drums (effective note, `+N crans`, `bend`, `✋ ÉTOUFFÉ` flash, pedal badge). |
| **`[4]`** | **Pedal gauge (`CC 11`)** | `0..127` position, active `STEP` offset or `BEND` value, lock status. |
| **`[5]`** | **♪ Notes** | `⇄ PAS / TONIQUE`, `▼/▲ G/D`, `∿ Gliss PAS`, `⏱ Durée`. |
| **`[6]`** | **♯ Gamme** | Scale (`♯`), root (`♩ Ton`), harmonization rule (`⌘`), `🔒 Écart LOCK / 🔓 Écart libre`. |
| **`[7]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `⇩ .MID`, `AUTO .MID`, `■ Stop`. |
| **`[8]`** | **⇅ Pédale** | Target (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `±2.0 st`, `⚿ Déverr.`. |
| **`[9]`** | **⚖ Équilibre & Diapason** | `A=... Hz`, `Offset MIDI`, `Accord : RPN / Bend`, `≈ Rés. vél.`, `G` and `D` gains (`−` / `＋`). |
| **`[10]`** | **⚡ Actions** | `♪ Test G/D`, `✋ Ét. G/D`, `⟲ Reset`, `⚠ PANIC`. |

## 4. Command-line options (CLI)
* `--list`: lists MIDI inputs/outputs and exits.
* `--lo` / `--hi`: left/right output port filters (default: `TimbalesLo` / `TimbalesHi`).
* `--mps` / `--choc`: hardware input port filters.
* `--no-gui`: console mode (verbose logs, exit with `Ctrl+C`).

## 5. Hardware mapping (MPS-10 & Chocolate Plus)
* `Note 60 / 62`: left / right hits.
* `Note 61 / 63`: mute left / right drum (explicit `note_off` + `CC 123`).
* `CC 11`: expression pedal.
* `PC 0–3`: presets or steps depending on mode; `PC 4–7`: long presses (`PAS/TONIQUE`, `Reset`, pedal target L/R); `PC 8–11`: R/L steps; `PC 12–13`: fine pitch L/R; `PC 14`: toggle `STEP`/`BEND`; `PC 15`: return to `STEP`.

## 6. Safety, shortcuts & persistence
* **Safety**: `CC 11 <= 5` deadzone → `0`, duplicate `Lo`/`Hi` port guard, forced bend reset on startup/phase change/`PANIC` (`CC 120` + `CC 123`), optional *pickup* lock until pedal returns to `0`.
* **Shortcuts**: `Space` (**PANIC**), `←` / `→` (phases), `F11` / `Esc` (full screen).
* **Persistence**: `presets.json`, `state.json` (including `ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`, `vel_resonance_comp`, `gain_left`, `gain_right`, `out_lo_filter`, `out_hi_filter`, `auto_export_mid`, `mid_bpm`, etc.), `recordings/session_<timestamp>.json` (with `meta`) and `.mid`.
