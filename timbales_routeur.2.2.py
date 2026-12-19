#!/usr/bin/env python3
"""
Timbales Router 2.1 (UI 1.0) :
MPS-10 + Chocolate Plus (SINCO) -> loopMIDI (Timbales) -> 2x Sforzando
"""
import argparse
import atexit
import collections
import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

import mido

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRESETS_PATH = os.path.join(BASE_DIR, "presets.json")
STATE_PATH = os.path.join(BASE_DIR, "state.json")
RECORDINGS_DIR = os.path.join(BASE_DIR, "recordings")

LEFT_NOTE = 60
RIGHT_NOTE = 62
LEFT_CH = 0
RIGHT_CH = 1

PEDAL_CC = 11
INVERT_PEDAL = False
PEDAL_DEADZONE = 5
PITCH_BEND_RANGE_SEMI = 2.0
NOTE_LEN = 2.0
RANGE_LOW, RANGE_HIGH = 38, 57

NAMES = ["Do", "Réb", "Ré", "Mib", "Mi", "Fa", "Solb", "Sol", "Lab", "La", "Sib", "Si"]
NOTE_NAMES = ["Do", "Do#", "Ré", "Ré#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
INTERVAL_NAMES = {
    0: "unisson", 1: "2de min.", 2: "2de maj.", 3: "3ce min.", 4: "3ce maj.",
    5: "4te", 6: "triton", 7: "5te", 8: "6te min.", 9: "6te maj.",
    10: "7e min.", 11: "7e maj.", 12: "octave",
}

SCALES = {
    "Chromatique": None,
    "Majeure": [0, 2, 4, 5, 7, 9, 11],
    "Mineure naturelle": [0, 2, 3, 5, 7, 8, 10],
    "Mineure harmonique": [0, 2, 3, 5, 7, 8, 11],
    "Pentatonique": [0, 2, 4, 7, 9],
}

DEFAULT_PRESETS = {
    "songs": {
        "Morceau exemple": [
            {"name": "Phase 1", "left": 46, "right": 53, "mode": "STEP", "pedal_target": "right"},
            {"name": "Phase 2", "left": 48, "right": 55, "mode": "STEP", "pedal_target": "right"},
        ]
    },
    "last_song": "Morceau exemple",
    "last_phase_index": 0,
}

DEFAULT_STATE = {
    "left": 46,
    "right": 53,
    "mode": "STEP",
    "pedal_mode": "STEP",
    "pedal_target": "right",
    "scale_name": "Chromatique",
    "scale_root": 0,
    "song": "Morceau exemple",
    "phase_index": 0,
}


def note_name(n):
    return f"{NAMES[n % 12]}{n // 12 - 1}"


def interval_text(semi):
    sign = "+" if semi >= 0 else "−"
    name = INTERVAL_NAMES.get(abs(semi), "")
    return f"{sign}{abs(semi)} demi-ton{'s' if abs(semi) > 1 else ''}" + (f"  ·  {name}" if name else "")


def clamp(n, low=0, high=127):
    return max(low, min(high, n))


def snap_to_scale(note, delta, scale_name, root):
    note = clamp(note, 24, 96)
    intervals = SCALES.get(scale_name)
    if not intervals:
        return clamp(note + delta, 24, 96)
    allowed = [n for n in range(24, 97) if ((n - root) % 12) in intervals]
    if not allowed:
        return clamp(note + delta, 24, 96)
    if delta > 0:
        higher = [n for n in allowed if n > note]
        return higher[0] if higher else allowed[-1]
    if delta < 0:
        lower = [n for n in allowed if n < note]
        return lower[-1] if lower else allowed[0]
    return min(allowed, key=lambda n: abs(n - note))


def pedal_to_bend_semitones(cc_value):
    if INVERT_PEDAL:
        cc_value = 127 - cc_value
    norm = cc_value / 127.0
    return (norm * 2.0 - 1.0) * PITCH_BEND_RANGE_SEMI


def semi_to_pitchwheel(semi):
    ratio = max(-1.0, min(1.0, semi / max(0.001, PITCH_BEND_RANGE_SEMI)))
    return max(-8192, min(8191, int(round(ratio * 8191))))


def load_json(path, fallback):
    if not os.path.exists(path):
        return json.loads(json.dumps(fallback))
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return json.loads(json.dumps(fallback))


def save_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def find_port(names, substring):
    if not substring or substring.lower() == "none":
        return None
    low = substring.lower()
    for n in names:
        if low in n.lower():
            return n
    return None


class Router:
    def __init__(self, out_filter="Timbales", mps_filter="MPS", choc_filter="SINCO", verbose=False):
        self.out_filter = out_filter
        self.mps_filter = mps_filter
        self.choc_filter = choc_filter
        self.verbose = verbose

        self.lock = threading.RLock()
        self.running = True
        self.timers = {}

        self.presets_data = load_json(PRESETS_PATH, DEFAULT_PRESETS)
        self.state = {**DEFAULT_STATE, **load_json(STATE_PATH, DEFAULT_STATE)}

        self.left = clamp(int(self.state.get("left", 46)), 24, 96)
        self.right = clamp(int(self.state.get("right", 53)), 24, 96)
        self.mode = self.state.get("mode", "STEP") if self.state.get("mode") in ("STEP", "TONIC") else "STEP"
        self.pedal_mode = "STEP"  # jamais de bend actif au démarrage
        self.pedal_target = self.state.get("pedal_target", "right")
        if self.pedal_target not in ("off", "left", "right"):
            self.pedal_target = "right"

        self.scale_name = self.state.get("scale_name", "Chromatique")
        if self.scale_name not in SCALES:
            self.scale_name = "Chromatique"
        self.scale_root = int(self.state.get("scale_root", 0)) % 12

        # Sécurité pédale : deadzone + pickup / soft takeover
        self.pedal_locked = True
        self.pedal_raw = None
        self.pedal_interval = None
        self.bend_semi = {"left": 0.0, "right": 0.0}
        self.last_hit = {"left": (0.0, 0), "right": (0.0, 0)}
        self.last_combo_time = 0.0

        self.out = None
        self.out_name = None
        self.mps_in = None
        self.mps_name = None
        self.choc_in = None
        self.choc_name = None

        self.recording = False
        self.record_start = 0.0
        self.recorded_events = []
        self.playing = False
        self._play_thread = None

        self.status = "Prêt"
        self.events = collections.deque(maxlen=30)
        self._saved = False

    def log(self, text):
        with self.lock:
            self.status = text
            self.events.append(text)
        if self.verbose:
            print(text, flush=True)

    def _record_event(self, kind, payload):
        if not self.recording:
            return
        self.recorded_events.append({
            "t": round(time.monotonic() - self.record_start, 4),
            "kind": kind,
            **payload,
        })

    def _send(self, msg):
        if self.out is None:
            return
        with self.lock:
            try:
                self.out.send(msg)
            except Exception:
                self._close_port("out")

    def _close_port(self, which):
        with self.lock:
            if which == "out" and self.out is not None:
                try:
                    self.out.close()
                except Exception:
                    pass
                self.out = None
                self.out_name = None
            elif which == "mps" and self.mps_in is not None:
                try:
                    self.mps_in.close()
                except Exception:
                    pass
                self.mps_in = None
                self.mps_name = None
            elif which == "choc" and self.choc_in is not None:
                try:
                    self.choc_in.close()
                except Exception:
                    pass
                self.choc_in = None
                self.choc_name = None

    def _listen_loop(self, port, source):
        try:
            for msg in port:
                if not self.running:
                    break
                self.handle(msg, source)
        except Exception:
            self._close_port(source)
            self.log(f"Port {source} déconnecté")

    def sync_ports_once(self):
        changed = False
        try:
            ins = mido.get_input_names()
            outs = mido.get_output_names()
        except Exception:
            return False

        target_out = find_port(outs, self.out_filter)
        if self.out is None and target_out:
            try:
                self.out = mido.open_output(target_out)
                self.out_name = target_out
                self.reset_bend_safety(force_step=True, lock_pedal=True)
                changed = True
            except Exception:
                self.out = None

        target_mps = find_port(ins, self.mps_filter)
        if self.mps_in is None and target_mps:
            try:
                self.mps_in = mido.open_input(target_mps)
                self.mps_name = target_mps
                threading.Thread(target=self._listen_loop, args=(self.mps_in, "mps"), daemon=True).start()
                changed = True
            except Exception:
                self.mps_in = None

        target_choc = find_port(ins, self.choc_filter)
        if self.choc_in is None and target_choc:
            try:
                self.choc_in = mido.open_input(target_choc)
                self.choc_name = target_choc
                threading.Thread(target=self._listen_loop, args=(self.choc_in, "choc"), daemon=True).start()
                changed = True
            except Exception:
                self.choc_in = None

        if changed:
            self.log(f"Ports actifs : {self.out_name or '—'} | MPS: {self.mps_name or '—'} | CHOC: {self.choc_name or '—'}")
        return changed

    def hotplug_loop(self):
        while self.running:
            try:
                ins = set(mido.get_input_names())
                outs = set(mido.get_output_names())
                if self.out_name and self.out_name not in outs:
                    self._close_port("out")
                if self.mps_name and self.mps_name not in inputs_fix(ins):
                    self._close_port("mps")
                if self.choc_name and self.choc_name not in ins:
                    self._close_port("choc")
            except Exception:
                pass
            self.sync_ports_once()
            time.sleep(1.5)

    def _channel_for(self, side):
        return LEFT_CH if side == "left" else RIGHT_CH

    def _send_pitchwheel(self, side, semi):
        ch = self._channel_for(side)
        self.bend_semi[side] = semi
        self._send(mido.Message("pitchwheel", channel=ch, pitch=semi_to_pitchwheel(semi)))

    def _reset_all_bends_locked(self):
        self._send_pitchwheel("left", 0.0)
        self._send_pitchwheel("right", 0.0)

    def reset_bend_safety(self, force_step=True, lock_pedal=True):
        with self.lock:
            self._reset_all_bends_locked()
            if force_step:
                self.pedal_mode = "STEP"
            self.pedal_locked = lock_pedal
            self.log("Bend remis à 0" + (" · pédale verrouillée (ramener à 0)" if lock_pedal else ""))

    def panic(self):
        with self.lock:
            for key, (timer, _) in list(self.timers.items()):
                timer.cancel()
                self._send(mido.Message("note_off", channel=key[0], note=key[1]))
            self.timers.clear()
            for ch in (LEFT_CH, RIGHT_CH):
                self._send(mido.Message("control_change", channel=ch, control=123, value=0))
            self.reset_bend_safety(force_step=True, lock_pedal=True)
            self.log("PANIC : notes coupées + bend à 0")

    def snapshot(self):
        with self.lock:
            return {
                "mode": self.mode,
                "pedal_mode": self.pedal_mode,
                "left": self.left,
                "right": self.right,
                "pedal_target": self.pedal_target,
                "pedal_raw": self.pedal_raw,
                "pedal_interval": self.pedal_interval,
                "pedal_locked": self.pedal_locked,
                "bend_semi": dict(self.bend_semi),
                "hit": dict(self.last_hit),
                "status": self.status,
                "recording": self.recording,
                "playing": self.playing,
                "out_name": self.out_name,
                "mps_name": self.mps_name,
                "choc_name": self.choc_name,
                "scale_name": self.scale_name,
                "scale_root": self.scale_root,
                "song": self.state.get("song", ""),
                "phase_index": int(self.state.get("phase_index", 0)),
            }

    def set_mode(self, mode):
        with self.lock:
            self.mode = mode
            self.log("Mode " + ("TONIQUE" if mode == "TONIC" else "PAS"))

    def set_pedal_target(self, target):
        with self.lock:
            self.pedal_target = target
            self.pedal_interval = None
            self.reset_bend_safety(force_step=True, lock_pedal=True)
            self.log(f"Pédale → {target}")

    def set_pedal_mode(self, pedal_mode):
        with self.lock:
            self._reset_all_bends_locked()
            self.pedal_mode = pedal_mode
            if pedal_mode == "BEND":
                if self.pedal_target == "off":
                    self.pedal_target = "right"
                self.pedal_locked = True
                self.log(f"PITCH FIN ({self.pedal_target}) · ramener pédale à 0")
            else:
                self.pedal_interval = None
                self.log("Pédale → DEMI-TONS")

    def set_fine_pitch_target(self, side):
        with self.lock:
            self.pedal_target = side
            self.pedal_mode = "BEND"
            self.pedal_locked = True
            self._reset_all_bends_locked()
            self.log(f"Pitch fin → {side} · ramener pédale à 0")

    def step(self, side, d):
        with self.lock:
            if side == "left":
                self.left = snap_to_scale(self.left, d, self.scale_name, self.scale_root)
            else:
                self.right = snap_to_scale(self.right, d, self.scale_name, self.scale_root)
            self.log(f"{'G' if side == 'left' else 'D'} → {note_name(self.left)} / {note_name(self.right)}")

    def set_tonic(self, note):
        with self.lock:
            delta = self.right - self.left
            self.left = clamp(note, 24, 96)
            self.right = clamp(self.left + delta, 24, 96)
            self.reset_bend_safety(force_step=True, lock_pedal=True)
            self.log(f"Tonique {note_name(self.left)} / {note_name(self.right)}")

    def reset(self):
        with self.lock:
            self.left, self.right = 46, 53
            self.pedal_interval = None
            self.reset_bend_safety(force_step=True, lock_pedal=True)
            self.log(f"Reset : {note_name(self.left)} / {note_name(self.right)}")

    def apply_phase(self, song, phase_index, lock_pedal=True):
        phases = self.presets_data.get("songs", {}).get(song, [])
        if not phases:
            return
        idx = max(0, min(len(phases) - 1, int(phase_index)))
        phase = phases[idx]
        with self.lock:
            self.left = clamp(int(phase.get("left", self.left)), 24, 96)
            self.right = clamp(int(phase.get("right", self.right)), 24, 96)
            target = phase.get("pedal_target", self.pedal_target)
            self.pedal_target = target if target in ("off", "left", "right") else "right"
            self.state["song"] = song
            self.state["phase_index"] = idx
            self._record_event("phase", {"song": song, "index": idx, "left": self.left, "right": self.right})
            self.reset_bend_safety(force_step=True, lock_pedal=lock_pedal)
            self.log(f"Phase : {song} — {phase.get('name', idx + 1)}")

    def save_current_phase(self, create_new=False):
        with self.lock:
            songs = self.presets_data.setdefault("songs", {})
            song = self.state.get("song") or "Morceau exemple"
            phases = songs.setdefault(song, [])
            idx = max(0, min(len(phases) - 1, int(self.state.get("phase_index", 0)))) if phases else 0
            entry = {
                "name": f"Phase {len(phases) + 1}" if create_new or not phases else phases[idx].get("name", f"Phase {idx + 1}"),
                "left": self.left,
                "right": self.right,
                "mode": "STEP",
                "pedal_target": self.pedal_target,
            }
            if create_new or not phases:
                phases.append(entry)
                idx = len(phases) - 1
            else:
                phases[idx] = entry
            self.state["song"] = song
            self.state["phase_index"] = idx
            self.presets_data["last_song"] = song
            self.presets_data["last_phase_index"] = idx
            save_json(PRESETS_PATH, self.presets_data)
            self.log(f"Sauvé : {song} / {entry['name']}")

    def on_pedal(self, raw_value):
        with self.lock:
            value = 0 if raw_value <= PEDAL_DEADZONE else raw_value
            self.pedal_raw = raw_value
            if self.pedal_target == "off":
                return
            if self.pedal_locked:
                if value == 0:
                    self.pedal_locked = False
                    self.log("Pédale accrochée à 0")
                return
            if self.pedal_mode == "BEND":
                other = "right" if self.pedal_target == "left" else "left"
                if self.bend_semi[other] != 0.0:
                    self._send_pitchwheel(other, 0.0)
                semi = pedal_to_bend_semitones(value)
                self._send_pitchwheel(self.pedal_target, semi)
                self._record_event("bend", {"side": self.pedal_target, "semi": semi})
            else:
                n = 11
                self.pedal_interval = 1 + min(n - 1, value * n // 128)

    def dispatch_pc(self, pc):
        now = time.monotonic()
        if pc in (12, 13):
            self.last_combo_time = now
        elif pc in (0, 1, 2, 3) and (now - self.last_combo_time) < 0.09:
            return
        if 0 <= pc <= 3:
            presets = [(53, 60), (55, 62), (57, 64), (50, 57)]
            self.left, self.right = presets[pc]
            self.reset_bend_safety(force_step=True, lock_pedal=True)
        elif pc == 4:
            self.set_mode("TONIC" if self.mode == "STEP" else "STEP")
        elif pc == 5:
            self.panic()
        elif pc == 6:
            self.set_pedal_target("left")
        elif pc == 7:
            self.set_pedal_target("right")
        elif pc in (8, 9):
            self.step("right", -1 if pc == 8 else 1)
        elif pc in (10, 11):
            self.step("left", -1 if pc == 10 else 1)
        elif pc == 12:
            self.set_fine_pitch_target("left")
        elif pc == 13:
            self.set_fine_pitch_target("right")
        elif pc == 14:
            self.set_pedal_mode("BEND" if self.pedal_mode == "STEP" else "STEP")
        elif pc == 15:
            self.set_pedal_mode("STEP")

    def play(self, ch, note, vel):
        key = (ch, note)
        token = object()
        with self.lock:
            old = self.timers.pop(key, None)
            if old:
                old[0].cancel()
                self._send(mido.Message("note_off", channel=ch, note=note))
            self._send(mido.Message("note_on", channel=ch, note=note, velocity=vel))
            timer = threading.Timer(NOTE_LEN, self._release, (key, token))
            timer.daemon = True
            self.timers[key] = (timer, token)
            timer.start()

    def _release(self, key, token):
        with self.lock:
            cur = self.timers.get(key)
            if cur and cur[1] is token:
                del self.timers[key]
                self._send(mido.Message("note_off", channel=key[0], note=key[1]))

    def hit(self, side, vel=100):
        with self.lock:
            ch = LEFT_CH if side == "left" else RIGHT_CH
            note = self.left if side == "left" else self.right
            self.play(ch, note, vel)
            self.last_hit[side] = (time.time(), vel)
            self._record_event("note_on", {"side": side, "note": note, "vel": vel})

    def handle(self, msg, source):
        if msg.type == "control_change" and msg.control == PEDAL_CC:
            self.on_pedal(msg.value)
        elif msg.type == "program_change" and source == "choc":
            self.dispatch_pc(msg.program)
        elif msg.type == "note_on" and msg.velocity > 0 and source == "mps":
            if msg.note == LEFT_NOTE:
                self.hit("left", msg.velocity)
            elif msg.note == RIGHT_NOTE:
                self.hit("right", msg.velocity)

    def toggle_record(self):
        with self.lock:
            if not self.recording:
                self.recorded_events = []
                self.record_start = time.monotonic()
                self.recording = True
                self.log("Enregistrement démarré")
            else:
                self.recording = False
                os.makedirs(RECORDINGS_DIR, exist_ok=True)
                path = os.path.join(RECORDINGS_DIR, f"session_{int(time.time())}.json")
                save_json(path, {"events": self.recorded_events})
                self.log(f"Enregistré : {os.path.basename(path)}")

    def start_replay(self, path):
        if self.playing or not os.path.exists(path):
            return
        events = load_json(path, {"events": []}).get("events", [])
        if not events:
            return

        def _worker():
            self.playing = True
            self.log(f"Replay : {os.path.basename(path)}")
            t0 = time.monotonic()
            try:
                for ev in events:
                    if not self.playing or not self.running:
                        break
                    wait = float(ev.get("t", 0.0)) - (time.monotonic() - t0)
                    if wait > 0:
                        time.sleep(wait)
                    kind = ev.get("kind")
                    if kind == "note_on":
                        self.hit(ev["side"], int(ev.get("vel", 100)))
                    elif kind == "bend":
                        self._send_pitchwheel(ev["side"], float(ev["semi"]))
                    elif kind == "phase":
                        self.apply_phase(ev["song"], int(ev["index"]), lock_pedal=True)
            finally:
                self._reset_all_bends_locked()
                self.playing = False
                self.log("Replay terminé")

        self._play_thread = threading.Thread(target=_worker, daemon=True)
        self._play_thread.start()

    def stop_replay(self):
        self.playing = False
        self._reset_all_bends_locked()

    def save_state(self):
        with self.lock:
            self.state["left"] = self.left
            self.state["right"] = self.right
            self.state["mode"] = self.mode
            self.state["pedal_mode"] = "STEP"
            self.state["pedal_target"] = self.pedal_target
            self.state["scale_name"] = self.scale_name
            self.state["scale_root"] = self.scale_root
            save_json(STATE_PATH, self.state)
            self.presets_data["last_song"] = self.state.get("song", "")
            self.presets_data["last_phase_index"] = int(self.state.get("phase_index", 0))
            save_json(PRESETS_PATH, self.presets_data)
            self._saved = True


def inputs_fix(ins):
    return ins


# ======================================================================
#  IHM tkinter (look 1.0 + fonctions 2.1)
# ======================================================================
BG, PANEL, PANEL_HI = "#14161c", "#1d2029", "#2c3140"
FG, MUTED, ACC, ACC2, BAD = "#e8eaf0", "#7b8194", "#f0b429", "#4fc3f7", "#ff6b6b"
DRUM = "#262b38"


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Gui:
    W, H = 760, 290
    CENTERS = {"left": 190, "right": 570}

    def __init__(self, root, router):
        self.root, self.r = root, router
        root.title("Timbales — MPS-10 / Chocolate (2x Sforzando)")
        root.configure(bg=BG)
        self.closing = False
        self.fullscreen = False

        self.preset_bar = tk.Frame(root, bg=BG)
        self.preset_bar.pack(fill="x", padx=18, pady=(10, 0))
        self._build_preset_bar()

        head = tk.Frame(root, bg=BG)
        head.pack(fill="x", padx=18, pady=(8, 0))
        tk.Label(head, text="TIMBALES", font=("Segoe UI", 16, "bold"), fg=ACC, bg=BG).pack(side="left")
        self.info_lbl = tk.Label(head, text="", font=("Segoe UI", 8), fg=MUTED, bg=BG, justify="right")
        self.info_lbl.pack(side="right")

        self.cv = tk.Canvas(root, width=self.W, height=self.H, bg=BG, highlightthickness=0)
        self.cv.pack(padx=18, pady=4)
        self._build_canvas()
        self._build_controls()

        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<space>", lambda _e: self.r.panic())
        root.bind("<Left>", lambda _e: self.go_phase(-1))
        root.bind("<Right>", lambda _e: self.go_phase(+1))

        self.refresh_combos()
        self.refresh()

    def _btn(self, parent, text, cmd, width=9, bg=PANEL, fg=FG):
        b = tk.Button(parent, text=text, command=cmd, width=width, bg=bg, fg=fg,
                      activebackground=PANEL_HI, activeforeground=FG, relief="flat", bd=0,
                      padx=5, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2")
        b.pack(side="left", padx=2)
        return b

    def _row(self, label):
        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", padx=18, pady=2)
        tk.Label(row, text=label, width=9, anchor="w", font=("Segoe UI", 9, "bold"), fg=MUTED, bg=BG).pack(side="left")
        return row

    def _build_preset_bar(self):
        self.song_var = tk.StringVar()
        self.phase_var = tk.StringVar()
        self.song_cb = tk.Spinbox(self.preset_bar, values=(), textvariable=self.song_var, width=18,
                                  bg=PANEL, fg=FG, buttonbackground=PANEL_HI, relief="flat",
                                  command=self.on_song_change)
        self.song_cb.pack(side="left", padx=2)
        self.phase_cb = tk.Spinbox(self.preset_bar, values=(), textvariable=self.phase_var, width=16,
                                   bg=PANEL, fg=FG, buttonbackground=PANEL_HI, relief="flat",
                                   command=self.on_phase_change)
        self.phase_cb.pack(side="left", padx=2)
        self._btn(self.preset_bar, "◀", lambda: self.go_phase(-1), 3)
        self._btn(self.preset_bar, "▶", lambda: self.go_phase(+1), 3)
        self._btn(self.preset_bar, "Sauver", lambda: (self.r.save_current_phase(False), self.refresh_combos()), 7)
        self._btn(self.preset_bar, "+Phase", lambda: (self.r.save_current_phase(True), self.refresh_combos()), 7)
        self._btn(self.preset_bar, "+Titre", self.new_song, 7)
        self._btn(self.preset_bar, "Renom", self.rename_phase, 7)
        self._btn(self.preset_bar, "Exp", self.export_setlist, 4)
        self._btn(self.preset_bar, "Imp", self.import_setlist, 4)

    def refresh_combos(self):
        songs = list(self.r.presets_data.get("songs", {}).keys())
        cur_song = self.r.state.get("song")
        if cur_song not in songs and songs:
            cur_song = songs[0]
        self.song_cb.configure(values=songs)
        if cur_song:
            self.song_var.set(cur_song)
        phases = self.r.presets_data.get("songs", {}).get(cur_song, [])
        labels = [f"{i + 1}:{p.get('name', 'Phase')}" for i, p in enumerate(phases)]
        self.phase_cb.configure(values=labels)
        idx = max(0, min(len(labels) - 1, int(self.r.state.get("phase_index", 0)))) if labels else 0
        if labels:
            self.phase_var.set(labels[idx])

    def on_song_change(self):
        s = self.song_var.get()
        if s in self.r.presets_data.get("songs", {}):
            self.r.apply_phase(s, 0, lock_pedal=True)
            self.refresh_combos()

    def on_phase_change(self):
        s = self.song_var.get()
        phases = self.r.presets_data.get("songs", {}).get(s, [])
        val = self.phase_var.get()
        for i, p in enumerate(phases):
            if val.startswith(f"{i + 1}:"):
                self.r.apply_phase(s, i, lock_pedal=True)
                break

    def go_phase(self, delta):
        s = self.r.state.get("song") or self.song_var.get()
        phases = self.r.presets_data.get("songs", {}).get(s, [])
        if not phases:
            return
        idx = max(0, min(len(phases) - 1, int(self.r.state.get("phase_index", 0)) + delta))
        self.r.apply_phase(s, idx, lock_pedal=True)
        self.refresh_combos()

    def new_song(self):
        name = simpledialog.askstring("Nouveau morceau", "Nom du morceau :", parent=self.root)
        if name and name.strip():
            songs = self.r.presets_data.setdefault("songs", {})
            songs.setdefault(name.strip(), [{
                "name": "Phase 1", "left": self.r.left, "right": self.r.right,
                "mode": "STEP", "pedal_target": self.r.pedal_target,
            }])
            self.r.state["song"] = name.strip()
            self.r.state["phase_index"] = 0
            save_json(PRESETS_PATH, self.r.presets_data)
            self.refresh_combos()

    def rename_phase(self):
        s = self.r.state.get("song")
        phases = self.r.presets_data.get("songs", {}).get(s, [])
        idx = int(self.r.state.get("phase_index", 0))
        if 0 <= idx < len(phases):
            new_name = simpledialog.askstring("Renommer phase", "Nom :", initialvalue=phases[idx].get("name", ""), parent=self.root)
            if new_name and new_name.strip():
                phases[idx]["name"] = new_name.strip()
                save_json(PRESETS_PATH, self.r.presets_data)
                self.refresh_combos()

    def export_setlist(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")], initialfile="setlist_export.json")
        if path:
            save_json(path, self.r.presets_data)

    def import_setlist(self):
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if path:
            data = load_json(path, {})
            if isinstance(data.get("songs"), dict):
                self.r.presets_data.setdefault("songs", {}).update(data["songs"])
                save_json(PRESETS_PATH, self.r.presets_data)
                self.refresh_combos()
            else:
                messagebox.showerror("Import", "Fichier JSON de setlist invalide.")

    def _build_canvas(self):
        cv = self.cv
        self.drum = {}
        for side, cx in self.CENTERS.items():
            cy, r = 115, 92
            ch = LEFT_CH + 1 if side == "left" else RIGHT_CH + 1
            oval = cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=DRUM, outline="#3a4052", width=5)
            title = cv.create_text(cx, cy - 54, text=("GAUCHE" if side == "left" else "DROITE") + f" · CH {ch}",
                                   fill=MUTED, font=("Segoe UI", 10, "bold"))
            name = cv.create_text(cx, cy - 4, text="", fill=FG, font=("Segoe UI", 38, "bold"))
            midi = cv.create_text(cx, cy + 42, text="", fill=MUTED, font=("Segoe UI", 11))
            badge = cv.create_text(cx, cy + 64, text="", fill=ACC2, font=("Segoe UI", 9, "bold"))
            self.drum[side] = dict(oval=oval, title=title, name=name, midi=midi, badge=badge)
        self.interval = cv.create_text(380, 112, text="", fill=ACC, font=("Segoe UI", 11, "bold"), justify="center")
        cv.create_rectangle(140, 232, 620, 252, fill=PANEL, outline="")
        self.pedal_fill = cv.create_rectangle(140, 232, 140, 252, fill=ACC2, outline="")
        self.pedal_text = cv.create_text(380, 272, text="", fill=MUTED, font=("Segoe UI", 10))
        cv.create_text(120, 242, text="pédale", fill=MUTED, font=("Segoe UI", 9), anchor="e")

    def _build_controls(self):
        r = self.r
        row = self._row("PAS / TEST")
        self._btn(row, "G −", lambda: r.step("left", -1), 6)
        self._btn(row, "G +", lambda: r.step("left", 1), 6)
        self._btn(row, "D −", lambda: r.step("right", -1), 6)
        self._btn(row, "D +", lambda: r.step("right", 1), 6)
        self._btn(row, "Test G", lambda: r.hit("left"), 7)
        self._btn(row, "Test D", lambda: r.hit("right"), 7)
        self._btn(row, "Reset", r.reset, 7)

        row = self._row("GAMME")
        self.scale_idx = list(SCALES.keys()).index(r.scale_name)
        self.root_idx = r.scale_root
        self.b_scale = self._btn(row, f"Gamme: {r.scale_name}", self.cycle_scale, 22)
        self.b_root = self._btn(row, f"Ton: {NOTE_NAMES[r.scale_root]}", self.cycle_root, 11)
        self._btn(row, "Rec", r.toggle_record, 7)
        self._btn(row, "Replay", self.pick_replay, 7)
        self._btn(row, "Stop", r.stop_replay, 6)
        self._btn(row, "F11", self.toggle_fullscreen, 5)

        row = self._row("PÉDALE")
        self.b_pedal = {
            "off": self._btn(row, "Coupée", lambda: r.set_pedal_target("off"), 8),
            "left": self._btn(row, "→ Gauche", lambda: r.set_pedal_target("left"), 8),
            "right": self._btn(row, "→ Droite", lambda: r.set_pedal_target("right"), 8),
        }
        self.b_pmode = {
            "STEP": self._btn(row, "Demi-tons", lambda: r.set_pedal_mode("STEP"), 9),
            "BEND": self._btn(row, "Pitch fin", lambda: r.set_pedal_mode("BEND"), 9),
        }
        self.b_lock = self._btn(row, "Déverr.", self.unlock_pedal, 8)
        self._btn(row, "PANIC", r.panic, 8, bg="#4a1c24", fg=BAD)

        self.status = tk.Label(self.root, text="", anchor="w", font=("Segoe UI", 10),
                               fg=FG, bg=PANEL, padx=10, pady=6)
        self.status.pack(fill="x", padx=18, pady=(6, 12))

    def cycle_scale(self):
        keys = list(SCALES.keys())
        self.scale_idx = (self.scale_idx + 1) % len(keys)
        self.r.scale_name = keys[self.scale_idx]
        self.b_scale.configure(text=f"Gamme: {self.r.scale_name}")

    def cycle_root(self):
        self.root_idx = (self.root_idx + 1) % 12
        self.r.scale_root = self.root_idx
        self.b_root.configure(text=f"Ton: {NOTE_NAMES[self.root_idx]}")

    def unlock_pedal(self):
        self.r.pedal_locked = False
        self.r.log("Pédale déverrouillée manuellement")

    def pick_replay(self):
        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        path = filedialog.askopenfilename(initialdir=RECORDINGS_DIR, filetypes=[("JSON", "*.json")])
        if path:
            self.r.start_replay(path)

    def toggle_fullscreen(self, _event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    @staticmethod
    def _active(btn, on):
        btn.configure(bg=ACC if on else PANEL, fg=BG if on else FG)

    def refresh(self):
        if self.closing:
            return
        s = self.r.snapshot()
        now = time.time()
        cv = self.cv

        self.info_lbl.configure(
            text=f"OUT: {s['out_name'] or 'DECO'} | MPS: {s['mps_name'] or 'DECO'} | CHOC: {s['choc_name'] or 'DECO'}"
        )

        for side in ("left", "right"):
            d, note = self.drum[side], s[side]
            ts, vel = s["hit"][side]
            t = max(0.0, 1 - (now - ts) / 0.4) * (0.35 + 0.65 * vel / 127)
            driven = s["pedal_target"] == side
            cv.itemconfig(d["oval"], fill=mix(DRUM, ACC, t), outline=ACC2 if driven else "#3a4052")
            out = note < RANGE_LOW or note > RANGE_HIGH
            bend = s["bend_semi"][side]
            bend_txt = f"  ·  bend {bend:+.2f}" if abs(bend) > 0.01 else ""
            cv.itemconfig(d["name"], text=note_name(note), fill=BAD if out else (BG if t > 0.5 else FG))
            cv.itemconfig(d["midi"], text=f"note {note}{bend_txt}" + ("  (hors tessiture)" if out else ""),
                          fill=BG if t > 0.5 else MUTED)
            cv.itemconfig(d["title"], fill=BG if t > 0.5 else MUTED)
            badge = ("◄ PITCH FIN ►" if s["pedal_mode"] == "BEND" else "◄ PÉDALE ►") if driven else ""
            cv.itemconfig(d["badge"], text=badge)

        cv.itemconfig(self.interval, text=interval_text(s["right"] - s["left"]).replace("  ·  ", "\n"))
        raw = s["pedal_raw"]
        cv.coords(self.pedal_fill, 140, 232, 140 + (480 * raw / 127 if raw is not None else 0), 252)

        lock_txt = "  ·  VERROUILLÉE (→0)" if s["pedal_locked"] else ""
        if s["pedal_target"] == "off":
            cv.itemconfig(self.pedal_text, text="pédale coupée")
        else:
            side = "gauche" if s["pedal_target"] == "left" else "droite"
            if s["pedal_mode"] == "BEND":
                cv.itemconfig(self.pedal_text, text=f"pitch fin → {side} · {s['bend_semi'][s['pedal_target']]:+.2f}{lock_txt}")
            else:
                cv.itemconfig(self.pedal_text, text=f"pédale → {side}{lock_txt}")

        for p, b in self.b_pedal.items():
            self._active(b, s["pedal_target"] == p)
        for pm, b in self.b_pmode.items():
            self._active(b, s["pedal_mode"] == pm)
        self._active(self.b_lock, not s["pedal_locked"])

        rec_tag = " [REC]" if s["recording"] else (" [REPLAY]" if s["playing"] else "")
        self.status.configure(text=s["status"] + rec_tag)
        self.root.after(40, self.refresh)


def main():
    p = argparse.ArgumentParser(description="Routeur MIDI timbales (2x Sforzando)")
    p.add_argument("--list", action="store_true")
    p.add_argument("--mps", default="MPS")
    p.add_argument("--choc", default="SINCO")
    p.add_argument("--out", default="Timbales")
    p.add_argument("--no-gui", action="store_true")
    args = p.parse_args()

    if args.list:
        print("Entrées :", *mido.get_input_names(), sep="\n  ")
        print("Sorties :", *mido.get_output_names(), sep="\n  ")
        return 0

    router = Router(out_filter=args.out, mps_filter=args.mps, choc_filter=args.choc, verbose=args.no_gui)
    atexit.register(lambda: router.save_state() if not router._saved else None)
    router.sync_ports_once()
    hotplug = threading.Thread(target=router.hotplug_loop, daemon=True)
    hotplug.start()

    try:
        if args.no_gui:
            print("Mode console actif (Ctrl+C pour quitter).")
            threading.Event().wait()
        else:
            root = tk.Tk()
            gui = Gui(root, router)

            def close():
                gui.closing = True
                router.running = False
                router.playing = False
                router._reset_all_bends_locked()
                router.save_state()
                for w in ("out", "mps", "choc"):
                    router._close_port(w)
                root.destroy()

            root.protocol("WM_DELETE_WINDOW", close)
            root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        router.running = False
        router.save_state()
        for w in ("out", "mps", "choc"):
            router._close_port(w)
    return 0


if __name__ == "__main__":
    sys.exit(main())