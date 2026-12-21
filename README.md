# Timbales Router (v2.23 — UI 2.0, Dual Output)

**Real-time Python MIDI router for orchestral digital timpani.** Connects a **Korg MPS-10** and an **M-VAVE Chocolate Plus (SINCO)** footswitch to **two independent Sforzando instances** via two **loopMIDI** virtual cables (`TimbalesLo` and `TimbalesHi`) on Windows (or two MIDI output ports to **Qsynth / FluidSynth** on Linux). The interface is **bilingual (FR/EN)**, includes a **music staff**, a **touch-friendly stage mode** with **hands-free** control from the pedalboard, and adapts to **small screens (XGA 1024×768)**.

> Other languages: [Français](timbales_router_fr.md)

## What's new (v2.17–v2.23 / UI 2.0)
* **Music staff**: a band under the drums shows the notes being played (left in amber, right in blue) in bass or treble clef, with accidentals and ledger lines. A hollow dashed note marks the note defined by the current phase whenever you have moved away from it (pedal steps, ± semitone), so you can check the phase's intonation at a glance. Toggle with `𝄞 Staff`.
* **Stage mode (`F9`, `🎭 Stage`)**: full-window view with the phase name very large, both notes in big type, the next phase as a preview, the staff, and large touch buttons (`◀ Previous`, `Next ▶`, `✋ Mute L / R`, `⚠ PANIC`). **Swipe left/right** to change phase.
* **Hands-free mode (`🦶 Hands-free`)**: the Chocolate pedalboard is dedicated to the setlist and mutes (previous/next phase, mute L/R; long presses for phase restart, `PANIC`, mute both, exit). Pads and expression pedal keep working.
* **Touch mode (`👆 Touch`)**: enlarged buttons in the main window.
* **Bilingual interface (FR/EN)**: `🌐 English` / `🌐 Français` switches buttons, tooltips, help, status messages, note names (`Do Ré Mi…` ↔ `C D E…`), intervals and scale names. The choice is saved. Song and phase names are left as you typed them.
* **Compact layout for small screens (XGA)**: automatic below 1000 px of screen height — cards on 3 columns, staff hidden by default, shorter texts under the drums, window sized to the screen. `--compact` / `--normal` force the layout.
* **Large-screen fix**: the default window no longer cuts off the status bar (3-column cards, 960 px default height, minimum height set from the content and the staff).
* **Notes card reorganised (v2.19)**: first row `∿ Gliss STEP`, `⏱ Length`, `⇄ STEP / TONIC`; second row `▼ L`, `▲ L`, `▼ R`, `▲ R`. The row break is forced, whatever the window width.
* **Sound selection on Windows (v2.23)**: the *Program Change* is now sent by default on Windows too, for **juicysfplugin** (FluidSynth-based `.sf2` player) inside **VSTHost** with ASIO — same behaviour as Qsynth on Linux. With Sforzando, launch once with `--no-send-pc` (remembered). See [installation](#2-installation--launch-windows).
* **Bluetooth page turner (v2.22)**: a LEKATO pedal (or any page turner that sends arrow keys) controls the router — `←` / `→`: phases, `↑` / `↓`: sounds. On Linux, the pedal is captured even when the window does not have focus. See [Bluetooth page turner](#bluetooth-page-turner-v222).
* **Sound selection (v2.21)**: `🎵 Sound` button (Balance & Pitch card) — click: next sound, right-click: previous sound. The router sends a *Program Change* on the L and R channels (programs `0`, `1` and `47` by default), sends it again whenever a port opens, and stores it in each phase. See [Changing sound](#changing-sound-v221).
* **Fixes (v2.20)**:
  * **`∿ Gliss STEP` fixed**: when a note is still ringing and you change note with `▼/▲`, the sound now glides in the right direction to the new note and stays there until the next stroke (previously it went the opposite way, then fell back to the old note). The next stroke, the end of the note, a mute or `PANIC` resets the *pitch bend* to zero. No glide if the interval exceeds the *pitch bend* range (`±2.0 st` by default): the new note sounds on the next stroke.
  * In `⇄ STEP` mode with `🔒 Interval LOCK`, both drums glide together.
  * Pedal target checked before it is applied (an invalid value gives `⊘ Off`).
* **Recording and Balance cards (layout)**: `■ Stop` now sits right after `▶ Replay`; in Balance & Pitch, `≈ Vel. res.` moves to the `Gain L` row and `Gain R` gets its own row.
* **Carried over from v2.14–v2.16**
  * Reference tuning & RPN (`ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`): `440 / 442 / 443 / 415 Hz`, MIDI output or visual marker only, tuning sent via **RPN 1/2** to keep the full *pitch bend* travel (*pitch bend* fallback available; `ref_tuning_hz` saved per phase). The pitch bend range is also sent to the synth via **RPN 0** whenever a port opens or the range changes.
  * Per-drum gain & velocity resonance compensation (`gain_left`, `gain_right`, `vel_resonance_comp`): `0.5×` to `1.5×` in `0.1×` steps; note length scaled by velocity (`0.65×` pp → `1.35×` ff, bypassed on fast rolls `< 0.18s`).
  * Explicit note-off tracking (`sounding`) so mutes and `∞` sustain release cleanly; `PANIC` sends `CC 120` + `CC 123`.
  * `STEP` pedal climbs **within the scale**, drum by drum (also with `🔒 Interval LOCK`).
  * Replay plays the **recorded notes, velocities and lengths** (no double gain).
  * Session metadata & self-contained `.MID`: JSON recordings store `meta` (`bend_range`, `tuning_semi`, `tuning_rpn`, `ref_tuning_hz`); `.MID` files embed RPN bend range and tuning on each track.
  * Dual `TimbalesLo` / `TimbalesHi` output, harmonisation & `🔒 Interval LOCK`, `∿ Gliss STEP`, `⏱ Length` (`0.5s`..`8.0s` or `∞ Hold`), automatic (`AUTO .MID`) and manual (`⇩ .MID`) MIDI export.

## Contents
1. [Architecture & routing](#1-architecture--routing)
2. [Installation & launch (Windows)](#2-installation--launch-windows)
3. [Interface reference](#3-interface-reference)
4. [Stage mode, touch & hands-free](#4-stage-mode-touch--hands-free)
5. [Screen sizes (XGA) & language](#5-screen-sizes-xga--language)
6. [Command-line options (CLI)](#6-command-line-options-cli)
7. [Hardware mapping (MPS-10 & Chocolate Plus)](#7-hardware-mapping-mps-10--chocolate-plus)
8. [Safety, shortcuts & persistence](#8-safety-shortcuts--persistence)

## 1. Architecture & routing

```text
[ Korg MPS-10 ]         (Notes 60/62 hits, 61/63 mute)   ──┐
                                                           ├──> [ timbales_routeur_2_23.py ]
[ M-VAVE Chocolate + ]  (PC 0 to 15 + CC 11 pedal)       ──┘       ├── TimbalesLo (CH 1) -> Sforzando #1 (Left)
                                                                   └── TimbalesHi (CH 2) -> Sforzando #2 (Right)
```

* **Left drum**: hit note `60` (mute: `61`), **MIDI channel 1** (`LEFT_CH = 0`), output `TimbalesLo`.
* **Right drum**: hit note `62` (mute: `63`), **MIDI channel 2** (`RIGHT_CH = 1`), output `TimbalesHi`.
* **Expression pedal**: `CC 11` (`STEP` offsets `0..+7` in scale or `BEND` fine pitch `±2.0 / 5.0 / 7.0 / 12.0 st`).
* **Monitored range**: MIDI notes `38` to `57` (highlighted in red outside it, on the drums, the staff and the stage view).

## 2. Installation & launch (Windows)

1. Install **Python 3.12 (64-bit)** (`tkinter` included; on Linux: `sudo apt install python3-tk`).
2. Install dependencies:
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Open **loopMIDI** and create two virtual ports: **`TimbalesLo`** and **`TimbalesHi`**.
4. Synth, either:
   * **VSTHost + juicysfplugin (`.sf2`, ASIO, recommended)** — a single program opens the sound card with ASIO (an ASIO driver usually accepts only one program at a time):
     1. In VSTHost, choose the card's **ASIO** driver (48 kHz, 128–256 sample buffer).
     2. MIDI inputs: select **only** `TimbalesLo` and `TimbalesHi` (Ctrl+click). Do **not** open the MPS-10 or the Chocolate: on Windows, a USB input can be read by only one program at a time, and the router needs them. No MIDI output to `TimbalesLo` / `TimbalesHi` (loopMIDI would mute the port as a loop).
     3. Load juicysfplugin **twice** (VST2, `.dll`) and drop the soundfont into each.
     4. VSTHost MIDI filters: **a ticked box = message blocked**. Left instance: tick channels **2 to 16**; right instance: tick channels **1 and 3 to 16**. Leave Notes, Control Change, Program Change and Pitch Bend unticked (block SysEx, Aftertouch, Clock, Active Sensing). MIDI device filter: all unticked.
     5. Save the VSTHost setup so that it reloads at start-up.
   * **2× Sforzando (`.sfz`)**: assign **`TimbalesLo`** to the first (left) and **`TimbalesHi`** to the second (right), then launch the router once with `--no-send-pc`.
5. Verify detected ports:
   ```powershell
   py -3.12 timbales_routeur_2_23.py --list
   ```
6. Launch (add `--compact` if the window does not fit your screen, see [section 5](#5-screen-sizes-xga--language)):
   ```powershell
   py -3.12 timbales_routeur_2_23.py
   ```

## 3. Interface reference

Button labels below are the English ones; the French labels are shown when you switch language (`🌐`).

| Area | Name | Main purpose |
| :--- | :--- | :--- |
| **`[1]`** | **Header** | Clickable port chips **`L·LO`**, **`R·HI`**, **`MPS`**, **`CHOC`**, tuning chip `A=... Hz`, `REC / REPLAY / READY / HANDS-FREE` badge, `🎭 Stage`, `🌐 Français`, `? Help`, `⛶ Fullscreen`. |
| **`[2]`** | **♪ Song & phases** | Song/phase selector, `◀ ▶`, `▣ Save`, `＋ Phase`, `♪ Title`, `✎ Rename`, `⇧ Export`, `⇩ Import`. |
| **`[3]`** | **Left & right drums** | Animated drums (effective note, `+N` steps, `bend`, `✋ MUTED` flash, pedal badge). On small screens the line under the note is shortened (`57 (+4)`). |
| **`[4]`** | **Pedal gauge (`CC 11`)** | `0..127` position, active `STEP` offset or `BEND` value, lock status. |
| **`[5]`** | **𝄞 Staff** | Notes being played (amber = left, blue = right, red = out of range), hollow dashed note = phase note, interval name (top left), tuning offset (top right). See [section 4](#4-stage-mode-touch--hands-free). |
| **`[6]`** | **♪ Notes** | Row 1: `∿ Gliss STEP`, `⏱ Length`, `⇄ STEP / TONIC`. Row 2: `▼/▲ L/R`. |
| **`[7]`** | **♯ Scale** | Scale (`♯`), root (`♩ Key`), harmonisation rule (`⌘`), `🔓 Free interval / 🔒 Interval LOCK`. |
| **`[8]`** | **● Recording** | `● Rec`, `▶ Replay`, `■ Stop`, `⇩ .MID`, `AUTO .MID`. |
| **`[9]`** | **⇅ Pedal** | Target (`⊘ Off`, `◀ Left`, `Right ▶`), mode (`♯ Semitones`, `∿ Fine pitch`), `±2.0 st`, `⚿ Unlock`. |
| **`[10]`** | **⚖ Balance & Pitch** | Row 1: `A=... Hz`, `Offset MIDI`, `Tuning: RPN / Bend`. Row 2: `Gain L` (`−` / `＋`) and `≈ Vel. res.`. Row 3: `Gain R` (`−` / `＋`) and `🎵 Sound`. |
| **`[11]`** | **⚡ Actions** | `♪ Test L/R`, `✋ Mute L/R`, `⟲ Reset`, `⚠ PANIC`, `🦶 Hands-free`, `𝄞 Staff`, `👆 Touch`. |

### Changing sound (v2.21)
* **`🎵 Sound 1 · P0`** shows the sound number and its MIDI program. Click: next sound; right-click: previous sound. A ringing note finishes its decay in the old sound; the next stroke uses the new one.
* **Sending**: *Program Change* on channels 1 and 2, preceded where needed by a bank select (`CC 0`, `CC 32`). It is sent again whenever a port opens, together with the *pitch bend* range and the tuning.
* **Phases**: `▣ Save` and `＋ Phase` store the sound (`"sound"` in `presets.json`). A phase without a sound (created before v2.21) keeps the current sound. In hands-free mode, the sound therefore changes with the phase.
* **Recordings**: sound changes are recorded and replayed.
* **Sound list**: `sounds` key in `state.json`, to edit while the router is closed. Each sound takes `program` (`0`–`127`), and optionally `bank` (`CC 0`), `bank_lsb` (`CC 32`) and `name` (label shown instead of `Sound N · Pxx`):
  ```json
  "sounds": [
    {"program": 0, "name": "Timpani A"},
    {"program": 1, "name": "Timpani B"},
    {"program": 47, "name": "GM Timpani"}
  ]
  ```
* **Qsynth (Linux)**: sending is on by default. If several `.sf2` files are loaded, give each one a *bank offset* in `Setup → Soundfonts` and set `bank` in the list; check that Qsynth's *MIDI Bank Select* mode matches (`gs`: `CC 0` only). Qsynth's `Channels` window shows the program received on each channel.
* **juicysfplugin (Windows)**: like Qsynth, it switches soundfont preset on *Program Change*; sending is on by default since v2.23. Bank select is not documented: keep the sounds in the same bank.
* **Sforzando (Windows)**: launch once with `--no-send-pc` (remembered), because Sforzando does not load another `.sfz` on *Program Change*: it uses it to switch articulation within the loaded instrument. The button then only changes the display.

### Bluetooth page turner (v2.22)
A page turner such as the **LEKATO** connects over Bluetooth as a keyboard and sends arrow keys. Left pedal = previous, right pedal = next, whatever its mode:

| Pedal mode | Keys | Action |
| :--- | :--- | :--- |
| Landscape | `←` / `→` | previous / next phase |
| Portrait | `↑` / `↓` | previous / next sound |
| (other page turners) | `Page Up` / `Page Down` | previous / next phase |

You change the LEKATO's mode by holding a pedal down for a few seconds (see its manual). The same keys work on the keyboard, in the main window and in stage mode, which also shows the current sound (`3 / 4 · 🎵 Sound 2 · P1`).

* **Windows**: the router window must be in the foreground. Avoid clicking in Sforzando while playing. After a choice in the song or phase selector, the router takes the focus back by itself.
* **Linux**: with `python-evdev` (`pip install evdev`), the router reads the pedal directly and **grabs** it: it works even when Qsynth is in front, and its arrow keys do not reach other windows. Your user must be in the `input` group (`sudo usermod -aG input $USER`, then log in again). The pedal is recognised by its name (containing `lekato` or `turner`); `--list` shows the names and `--turner NAME` picks another one. Without `evdev`, or without permissions, it works as on Windows.
* The status bar shows `Page turner: <name>` when the pedal is captured, and `Page turner disconnected` when it goes to sleep.
* Bluetooth latency (a few tens of ms) is fine for changing phase or sound, not for playing notes in time.

## 4. Stage mode, touch & hands-free

### Stage mode
Open it with `🎭 Stage` or **`F9`**; leave with `✕ Exit stage` or **`Esc`**.

* **Top bar**: `🦶 Hands-free` button, song name (with `● REC` while recording), `✕ Exit stage`.
* **Centre**: phase name (very large), position `n / total`, left and right notes in big type, interval name, next phase (`Next: …` or `End of song`).
* **Staff** under the notes, and three rows of large buttons: `◀ Previous` / `Next ▶`, then `✋ Mute L` / `⚠ PANIC` / `✋ Mute R`.
* **Swipe**: a mostly horizontal drag of at least 60 px and at least 12 % of the width changes phase — **left = next, right = previous**. It also works on the drums area of the main window. Vertical gestures are ignored.
* The first/last phase of a song is never wrapped: pressing past the end only logs `Last phase of the song` / `First phase of the song`.

### Hands-free mode
`🦶 Hands-free` (in **⚡ Actions** or in the stage top bar) dedicates the Chocolate pedalboard to the setlist and opens the stage view. The `HANDS-FREE` badge appears in the header. The mode is **not saved** between launches.

| Chocolate message | Press | Action |
| :--- | :--- | :--- |
| `PC 0` (button A) | short | previous phase |
| `PC 1` (button B) | short | next phase |
| `PC 2` (button C) | short | mute left drum |
| `PC 3` (button D) | short | mute right drum |
| `PC 4` (button A) | long | restart the current phase |
| `PC 5` (button B) | long | `PANIC` |
| `PC 6` (button C) | long | mute both drums |
| `PC 7` (button D) | long | leave hands-free |

`PC 8–15` are ignored while the mode is active. The pads (`MPS`) and the expression pedal (`CC 11`) work as usual. Outside hands-free mode the pedalboard recovers its normal mapping ([section 7](#7-hardware-mapping-mps-10--chocolate-plus)).

### Staff
* **Clef**: treble clef when the highest of the two notes is at or above MIDI `62` (D4), bass clef otherwise.
* **Filled notes**: effective notes (pedal offset included), labelled `L Bb2` / `R F3` (`G` / `D` in French). Red = outside `38`–`57`.
* **Hollow dashed note, labelled `phase`**: the note stored in the current phase, shown only when the played note differs from it.
* **Top left**: interval name. **Top right**: tuning offset, e.g. `A=442 Hz · +8 ct` (or `(marker)` when the offset is visual only); hidden at `440 Hz`.
* **Clef symbol**: it uses the *Segoe UI Symbol* font; without it a text label (`F` / `G`, or `Fa` / `Sol`) replaces it. If the symbol is misplaced on your system, adjust `CLEF_DY` near `StaffView` in the script.

### Touch mode
`👆 Touch` enlarges the padding of every button of the main window (×1.5, ×1.25 in compact layout). On a small screen prefer the **stage mode**, which is designed for touch.

## 5. Screen sizes (XGA) & language

### Layouts
| | **Compact** | **Normal** |
| :--- | :--- | :--- |
| **Chosen when** | screen height `< 1000 px` (XGA 1024×768, laptops), or `--compact` | taller screens, or `--normal` |
| **Default window** | screen size minus margins (e.g. 1016×700 on XGA), top-left | 1120×960 |
| **Minimum height** | about 625 px (about 700 px with the staff) | about 780 px (about 900 px with the staff) |
| **Staff** | hidden by default (shown with `𝄞 Staff`), shorter band | shown by default |
| **Cards** | 3 columns from 940 px wide, then 2, then 1 | same |
| **Footer** | no shortcut line | shortcut line shown |

The staff choice (`𝄞 Staff`) is saved and takes priority over the default. If the window does not fit (for example with Windows display scaling at 125–150 %), start with `--compact`.

### Language
`🌐 English` / `🌐 Français` rebuilds the whole interface in the other language and saves the choice (`lang` in `state.json`). Note names follow the language (`Sib2` ↔ `Bb2`, `Do` ↔ `C`). Song names, phase names and file names are never translated.

## 6. Command-line options (CLI)
* `--list`: lists MIDI inputs/outputs and exits.
* `--lo` / `--hi`: left/right output port filters (default: `TimbalesLo` / `TimbalesHi`).
* `--mps` / `--choc`: hardware input port filters.
* `--no-gui`: console mode (verbose logs, exit with `Ctrl+C`).
* `--compact`: forces the compact layout (small screens, XGA).
* `--normal`: forces the normal layout.
* `--turner NAME` (Linux): name, or part of the name, of the Bluetooth page turner (default: `lekato`, `turner`); `--turner none` disables direct capture. `--list` also shows input devices.
* `--send-pc` / `--no-send-pc`: forces or disables sending the selected sound's *Program Change* (default: sent; `--no-send-pc` for Sforzando; the choice is remembered).

## 7. Hardware mapping (MPS-10 & Chocolate Plus)
* `Note 60 / 62`: left / right hits.
* `Note 61 / 63`: mute left / right drum (explicit `note_off` + `CC 123`).
* `CC 11`: expression pedal.
* `PC 0–3`: presets or steps depending on mode; `PC 4–7`: long presses (`STEP/TONIC`, `Reset`, pedal target L/R); `PC 8–11`: R/L steps; `PC 12–13`: fine pitch L/R; `PC 14`: toggle `STEP`/`BEND`; `PC 15`: return to `STEP`.
* **In hands-free mode** `PC 0–7` change meaning and `PC 8–15` are ignored: see the table in [section 4](#4-stage-mode-touch--hands-free).

## 8. Safety, shortcuts & persistence
* **Safety**: `CC 11 <= 5` deadzone → `0`, duplicate `Lo`/`Hi` port guard, forced bend reset on startup/phase change/`PANIC` (`CC 120` + `CC 123`), optional *pickup* lock until pedal returns to `0`, notes released and ports closed when the window closes.
* **Shortcuts**: `Space` (**PANIC**), `←` / `→` and `Page Up` / `Page Down` (phases), `↑` / `↓` (sounds), `F9` (stage mode), `F11` (full screen), `Esc` (leave stage mode, otherwise leave full screen).
* **Persistence**: `presets.json`, `state.json` (including `ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`, `vel_resonance_comp`, `gain_left`, `gain_right`, `out_lo_filter`, `out_hi_filter`, `auto_export_mid`, `mid_bpm`, and since v2.17 `lang`, `touch`, `show_staff`, and since v2.21 `sounds`, `sound_index`, and since v2.22 `turner_filters`, and since v2.23 `send_pc` — which replaces `send_program`), `recordings/session_<timestamp>.json` (with `meta`) and `.mid`.
