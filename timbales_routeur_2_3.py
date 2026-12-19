#!/usr/bin/env python3
"""
Timbales Router 2.3 (UI 2.0) :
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
from tkinter import font as tkfont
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
#  IHM tkinter (UI 2.0 : responsive, plein écran, icônes, aide contextuelle)
# ======================================================================
BG, PANEL, PANEL_HI = "#14161c", "#1d2029", "#2c3140"
FG, MUTED, ACC, ACC2, BAD = "#e8eaf0", "#7b8194", "#f0b429", "#4fc3f7", "#ff6b6b"
OK = "#5fd68a"
DRUM = "#262b38"
CARD, EDGE = "#191c25", "#2a2f3d"
BTN, BTN_HI = "#2a2f3e", "#3a4158"

DEFAULT_HINT = "ⓘ  Survole un bouton pour voir à quoi il sert."
HELP_TEXT = """RACCOURCIS
  Espace          PANIC (coupe tout, remet les bends à 0)
  ←  /  →         phase précédente / suivante
  F11             plein écran       Échap : quitter le plein écran

NOTES
  ▼ / ▲ G et D    descend / monte la note gauche ou droite
                  (en suivant la gamme choisie)
  ♪ Test          joue la note pour vérifier le son
  ⟲ Reset         revient aux notes de la phase en cours

PÉDALE
  Cible           quel tambour est piloté par la pédale
  Demi-tons       la pédale change la note par pas
  Pitch fin       la pédale fait un glissando continu
  VERROUILLÉE     ramène la pédale à 0 pour la reprendre,
                  ou clique sur « ⚿ Déverr. »

PASTILLES (en haut)
  ● vert = port MIDI connecté, ● rouge = absent (rebranche, ça se reconnecte seul)
"""


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Flow(tk.Frame):
    """Conteneur qui répartit ses enfants sur plusieurs lignes selon sa largeur."""

    def __init__(self, parent, bg, gap=3):
        super().__init__(parent, bg=bg)
        self.items, self.gap, self._fw, self._sig = [], gap, 0, None
        self.bind("<Configure>", self._on_cfg)

    def add(self, w, glue=False):
        w._glue = glue
        self.items.append(w)
        self.after_idle(self.relayout)

    def _on_cfg(self, e):
        if e.width != self._fw:
            self._fw = e.width
            self.relayout()

    def relayout(self):
        width = self._fw if self._fw > 1 else 10 ** 6
        g = self.gap
        x = y = rowh = 0
        placed = []
        for i, w in enumerate(self.items):
            ww, wh = w.winfo_reqwidth() + 2 * g, w.winfo_reqheight() + 2 * g
            need = ww
            if w._glue and i + 1 < len(self.items):
                need += self.items[i + 1].winfo_reqwidth() + 2 * g
            if x and x + need > width:
                x, y, rowh = 0, y + rowh, 0
            placed.append((w, x + g, y + g))
            x += ww
            rowh = max(rowh, wh)
        total = y + rowh
        sig = (tuple((id(w), px, py) for w, px, py in placed), total)
        if sig == self._sig:
            return
        self._sig = sig
        for w, px, py in placed:
            w.place(in_=self, x=px, y=py)
        self.configure(height=max(total, 1))


class Gui:
    BASE_W, BASE_H = 1100, 760
    UI_FONTS = ("btn", "lbl", "small", "title", "card", "status")

    def __init__(self, root, router):
        self.root, self.r = root, router
        root.title("Timbales — MPS-10 / Chocolate (2x Sforzando)")
        root.configure(bg=BG)
        root.geometry(f"{self.BASE_W}x{self.BASE_H}")
        root.minsize(640, 720)
        self.closing = False
        self.fullscreen = False
        self.scale = 1.0
        self.buttons, self.flows, self.cards = [], [], []
        self._cols = 0
        self.g = (0, 1, 0, 1)
        self._make_fonts()

        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(2, weight=1, minsize=190)

        self._build_header()
        self._build_preset_bar()
        self.cv = tk.Canvas(root, bg=BG, highlightthickness=0, height=200)
        self.cv.grid(row=2, column=0, sticky="nsew", padx=14, pady=4)
        self._build_canvas()
        self.cv.bind("<Configure>", lambda _e: self._layout_canvas())
        self._build_controls()
        self._build_footer()

        root.bind("<Configure>", self._on_root_cfg)
        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<Escape>", self.exit_fullscreen)
        root.bind("<space>", lambda _e: self.r.panic())
        root.bind("<Left>", lambda _e: self.go_phase(-1))
        root.bind("<Right>", lambda _e: self.go_phase(+1))

        self.refresh_combos()
        self.root.after_idle(self._reflow_cards)
        self.refresh()

    # ---------- polices / échelle ----------
    def _make_fonts(self):
        F, fam = tkfont.Font, "Segoe UI"
        self.f = {
            "btn": F(family=fam, size=10, weight="bold"),
            "lbl": F(family=fam, size=9, weight="bold"),
            "small": F(family=fam, size=9),
            "title": F(family=fam, size=18, weight="bold"),
            "card": F(family=fam, size=10, weight="bold"),
            "status": F(family=fam, size=11),
            "d_name": F(family=fam, size=38, weight="bold"),
            "d_title": F(family=fam, size=10, weight="bold"),
            "d_mid": F(family=fam, size=11),
            "d_badge": F(family=fam, size=9, weight="bold"),
            "interval": F(family=fam, size=12, weight="bold"),
            "pedal": F(family=fam, size=10),
        }
        self._base = {k: self.f[k].cget("size") for k in self.UI_FONTS}

    def _on_root_cfg(self, e):
        if e.widget is not self.root:
            return
        s = max(0.85, min(1.8, min(e.width / self.BASE_W, e.height / self.BASE_H)))
        if abs(s - self.scale) > 0.04:
            self.scale = s
            for k in self.UI_FONTS:
                self.f[k].configure(size=max(7, int(round(self._base[k] * s))))
            for b in self.buttons:
                b.configure(padx=int(10 * s), pady=int(5 * s))
            for fl in self.flows:
                fl.after_idle(fl.relayout)
            self._layout_canvas()

    # ---------- briques ----------
    def _btn(self, parent, text, cmd, hint="", bg=BTN, fg=FG):
        b = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=BTN_HI,
                      activeforeground=FG, relief="flat", bd=0, padx=10, pady=5,
                      font=self.f["btn"], cursor="hand2", takefocus=0)
        b._base_bg, b._base_fg = bg, fg
        b.bind("<Enter>", lambda _e: self.hint.configure(text="ⓘ  " + hint if hint else DEFAULT_HINT))
        b.bind("<Leave>", lambda _e: self.hint.configure(text=DEFAULT_HINT))
        self.buttons.append(b)
        parent.add(b)
        return b

    def _label(self, parent, text, font="lbl", fg=MUTED, bg=CARD):
        lb = tk.Label(parent, text=text, font=self.f[font], fg=fg, bg=bg)
        parent.add(lb, glue=True)
        return lb

    def _card(self, parent, title):
        card = tk.Frame(parent, bg=CARD, highlightbackground=EDGE, highlightthickness=1)
        tk.Label(card, text=title, font=self.f["card"], fg=ACC, bg=CARD, anchor="w").pack(fill="x", padx=10, pady=(8, 0))
        fl = Flow(card, CARD)
        fl.pack(fill="x", padx=8, pady=(2, 8))
        self.flows.append(fl)
        return card, fl

    @staticmethod
    def _active(btn, on, color=ACC):
        btn.configure(bg=color if on else btn._base_bg, fg=BG if on else btn._base_fg)

    # ---------- en-tête ----------
    def _build_header(self):
        head = tk.Frame(self.root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 0))
        head.grid_columnconfigure(1, weight=1)
        tk.Label(head, text="♫  TIMBALES", font=self.f["title"], fg=ACC, bg=BG).grid(row=0, column=0, sticky="w", padx=(4, 12))
        fl = Flow(head, BG)
        fl.grid(row=0, column=1, sticky="ew")
        self.flows.append(fl)
        self.chips = {}
        for key in ("out", "mps", "choc", "state"):
            lb = tk.Label(fl, text="", font=self.f["small"], fg=MUTED, bg=CARD, padx=8, pady=3,
                          highlightbackground=EDGE, highlightthickness=1)
            fl.add(lb)
            self.chips[key] = lb
        hb = tk.Frame(head, bg=BG)
        hb.grid(row=0, column=2, sticky="e")
        for text, cmd, hint in (("?  Aide", self.show_help, "Affiche les raccourcis et le rôle de chaque zone."),
                                ("⛶  Plein écran", self.toggle_fullscreen, "Bascule le plein écran (F11). Échap pour quitter.")):
            b = tk.Button(hb, text=text, command=cmd, bg=BTN, fg=FG, activebackground=BTN_HI, activeforeground=FG,
                          relief="flat", bd=0, padx=10, pady=5, font=self.f["btn"], cursor="hand2", takefocus=0)
            b._base_bg, b._base_fg = BTN, FG
            b.bind("<Enter>", lambda _e, h=hint: self.hint.configure(text="ⓘ  " + h))
            b.bind("<Leave>", lambda _e: self.hint.configure(text=DEFAULT_HINT))
            b.pack(side="left", padx=2)
            self.buttons.append(b)

    # ---------- barre morceau / phase ----------
    def _build_preset_bar(self):
        card, fl = self._card(self.root, "♪  MORCEAU & PHASES")
        card.grid(row=1, column=0, sticky="ew", padx=14, pady=(8, 2))
        self.song_var, self.phase_var = tk.StringVar(), tk.StringVar()
        sp = dict(bg=BTN, fg=FG, buttonbackground=BTN_HI, relief="flat", font=self.f["btn"], insertbackground=FG)
        self._label(fl, "Morceau")
        self.song_cb = tk.Spinbox(fl, values=(), textvariable=self.song_var, width=18, command=self.on_song_change, **sp)
        fl.add(self.song_cb)
        self._label(fl, "Phase")
        self.phase_cb = tk.Spinbox(fl, values=(), textvariable=self.phase_var, width=16, command=self.on_phase_change, **sp)
        fl.add(self.phase_cb)
        self._btn(fl, "◀", lambda: self.go_phase(-1), "Phase précédente (touche ←).")
        self._btn(fl, "▶", lambda: self.go_phase(+1), "Phase suivante (touche →).")
        self._btn(fl, "▣  Sauver", lambda: (self.r.save_current_phase(False), self.refresh_combos()),
                  "Enregistre les notes actuelles dans la phase en cours.")
        self._btn(fl, "＋  Phase", lambda: (self.r.save_current_phase(True), self.refresh_combos()),
                  "Crée une nouvelle phase avec les notes actuelles.")
        self._btn(fl, "♪  Titre", self.new_song, "Crée un nouveau morceau.")
        self._btn(fl, "✎  Renom.", self.rename_phase, "Renomme la phase en cours.")
        self._btn(fl, "⇧  Export", self.export_setlist, "Exporte la setlist complète dans un fichier JSON.")
        self._btn(fl, "⇩  Import", self.import_setlist, "Importe une setlist JSON (fusionne avec l'existante).")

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

    # ---------- canvas (tambours + jauge pédale) ----------
    def _build_canvas(self):
        cv, f = self.cv, self.f
        self.drum = {}
        for side in ("left", "right"):
            ch = LEFT_CH + 1 if side == "left" else RIGHT_CH + 1
            oval = cv.create_oval(0, 0, 1, 1, fill=DRUM, outline=EDGE, width=5)
            title = cv.create_text(0, 0, text=("GAUCHE" if side == "left" else "DROITE") + f" · CH {ch}",
                                   fill=MUTED, font=f["d_title"])
            name = cv.create_text(0, 0, text="", fill=FG, font=f["d_name"])
            midi = cv.create_text(0, 0, text="", fill=MUTED, font=f["d_mid"])
            badge = cv.create_text(0, 0, text="", fill=ACC2, font=f["d_badge"])
            self.drum[side] = dict(oval=oval, title=title, name=name, midi=midi, badge=badge)
        self.interval = cv.create_text(0, 0, text="", fill=ACC, font=f["interval"], justify="center")
        self.pedal_track = cv.create_rectangle(0, 0, 1, 1, fill=PANEL, outline=EDGE)
        self.pedal_fill = cv.create_rectangle(0, 0, 1, 1, fill=ACC2, outline="")
        self.pedal_mid = cv.create_line(0, 0, 1, 1, fill=MUTED)
        self.pedal_cap = cv.create_text(0, 0, text="PÉDALE", fill=MUTED, font=f["d_badge"], anchor="e")
        self.pedal_min = cv.create_text(0, 0, text="0", fill=MUTED, font=f["small"], anchor="nw")
        self.pedal_max = cv.create_text(0, 0, text="127", fill=MUTED, font=f["small"], anchor="ne")
        self.pedal_text = cv.create_text(0, 0, text="", fill=MUTED, font=f["pedal"], anchor="n")

    def _layout_canvas(self):
        cv = self.cv
        w, h = max(cv.winfo_width(), 300), max(cv.winfo_height(), 160)
        gauge_h = max(14, int(h * 0.06))
        txt_h = int(24 * self.scale)
        y0 = h - txt_h - gauge_h - 8
        y1 = y0 + gauge_h
        top = y0 - 10
        r = max(30, int(min(w * 0.17, top * 0.46)))
        cy = top // 2 + 2

        f = self.f
        f["d_name"].configure(size=max(14, int(r * 0.41)))
        f["d_title"].configure(size=max(7, int(r * 0.11)))
        f["d_mid"].configure(size=max(8, int(r * 0.12)))
        f["d_badge"].configure(size=max(7, int(r * 0.10)))
        f["interval"].configure(size=max(8, int(r * 0.14)))
        f["pedal"].configure(size=max(8, int(10 * self.scale)))

        for side, cx in (("left", int(w * 0.25)), ("right", int(w * 0.75))):
            d = self.drum[side]
            cv.coords(d["oval"], cx - r, cy - r, cx + r, cy + r)
            cv.itemconfigure(d["oval"], width=max(3, int(r * 0.055)))
            cv.coords(d["title"], cx, cy - r * 0.59)
            cv.coords(d["name"], cx, cy - r * 0.04)
            cv.coords(d["midi"], cx, cy + r * 0.46)
            cv.coords(d["badge"], cx, cy + r * 0.70)
        gap = int(w * 0.5 - 2 * r)
        cv.coords(self.interval, w // 2, cy)
        cv.itemconfigure(self.interval, width=max(60, gap - 10))

        x0, x1 = int(w * 0.14), int(w * 0.86)
        self.g = (x0, x1, y0, y1)
        cv.coords(self.pedal_track, x0, y0, x1, y1)
        xm = x0 + (x1 - x0) * 64 / 127
        cv.coords(self.pedal_mid, xm, y0 - 3, xm, y1 + 3)
        cv.coords(self.pedal_cap, x0 - 10, (y0 + y1) // 2)
        cv.coords(self.pedal_min, x0, y1 + 3)
        cv.coords(self.pedal_max, x1, y1 + 3)
        cv.coords(self.pedal_text, w // 2, y1 + 3)
        cv.tag_raise(self.pedal_mid)

    # ---------- commandes ----------
    def _build_controls(self):
        r = self.r
        self.cards_frame = tk.Frame(self.root, bg=BG)
        self.cards_frame.grid(row=3, column=0, sticky="ew", padx=10)
        self.cards_frame.bind("<Configure>", lambda _e: self._reflow_cards())

        card, fl = self._card(self.cards_frame, "♪  NOTES")
        self.cards.append(card)
        self._btn(fl, "▼  G", lambda: r.step("left", -1), "Descend la note du tambour gauche d'un pas.")
        self._btn(fl, "▲  G", lambda: r.step("left", 1), "Monte la note du tambour gauche d'un pas.")
        self._btn(fl, "▼  D", lambda: r.step("right", -1), "Descend la note du tambour droit d'un pas.")
        self._btn(fl, "▲  D", lambda: r.step("right", 1), "Monte la note du tambour droit d'un pas.")
        self._btn(fl, "♪  Test G", lambda: r.hit("left"), "Joue le tambour gauche pour vérifier le son.")
        self._btn(fl, "♪  Test D", lambda: r.hit("right"), "Joue le tambour droit pour vérifier le son.")
        self._btn(fl, "⟲  Reset", r.reset, "Remet les notes de départ.")

        card, fl = self._card(self.cards_frame, "♯  GAMME")
        self.cards.append(card)
        self.scale_idx = list(SCALES.keys()).index(r.scale_name)
        self.root_idx = r.scale_root
        self.b_scale = self._btn(fl, f"♯  {r.scale_name}", self.cycle_scale,
                                 "Change la gamme : les pas ▲ ▼ suivent ses notes.")
        self.b_root = self._btn(fl, f"♩  Ton : {NOTE_NAMES[r.scale_root]}", self.cycle_root,
                                "Change la tonique de la gamme.")

        card, fl = self._card(self.cards_frame, "●  ENREGISTREMENT")
        self.cards.append(card)
        self.b_rec = self._btn(fl, "●  Rec", r.toggle_record, "Démarre / arrête l'enregistrement de ton jeu.")
        self._btn(fl, "▶  Replay", self.pick_replay, "Choisit un enregistrement et le rejoue.")
        self._btn(fl, "■  Stop", r.stop_replay, "Arrête le replay en cours.")

        card, fl = self._card(self.cards_frame, "⇅  PÉDALE")
        self.cards.append(card)
        self._label(fl, "Cible")
        self.b_pedal = {
            "off": self._btn(fl, "⊘  Coupée", lambda: r.set_pedal_target("off"), "La pédale ne pilote rien."),
            "left": self._btn(fl, "◀  Gauche", lambda: r.set_pedal_target("left"), "La pédale pilote le tambour gauche."),
            "right": self._btn(fl, "Droite  ▶", lambda: r.set_pedal_target("right"), "La pédale pilote le tambour droit."),
        }
        self._label(fl, "Mode")
        self.b_pmode = {
            "STEP": self._btn(fl, "♯  Demi-tons", lambda: r.set_pedal_mode("STEP"), "La pédale change la note par demi-tons."),
            "BEND": self._btn(fl, "∿  Pitch fin", lambda: r.set_pedal_mode("BEND"), "La pédale fait un glissando continu."),
        }
        self.b_lock = self._btn(fl, "⚿  Déverr.", self.unlock_pedal,
                                "Déverrouille la pédale sans la ramener à 0.")
        self._btn(fl, "⚠  PANIC", r.panic, "Coupe toutes les notes (touche Espace).", bg="#4a1c24", fg=BAD)

    def _reflow_cards(self):
        w = self.cards_frame.winfo_width()
        cols = 4 if w >= 1400 else (2 if w >= 560 else 1)
        if cols == self._cols:
            return
        self._cols = cols
        for c in range(4):
            self.cards_frame.grid_columnconfigure(c, weight=0, uniform="")
        for i, card in enumerate(self.cards):
            card.grid(row=i // cols, column=i % cols, sticky="nsew", padx=4, pady=4)
        for c in range(cols):
            self.cards_frame.grid_columnconfigure(c, weight=1, uniform="cards")

    def _build_footer(self):
        foot = tk.Frame(self.root, bg=BG)
        foot.grid(row=4, column=0, sticky="ew", padx=14, pady=(2, 10))
        foot.grid_columnconfigure(0, weight=1)
        self.status = tk.Label(foot, text="", anchor="w", font=self.f["status"], fg=FG, bg=PANEL, padx=10, pady=6)
        self.status.grid(row=0, column=0, sticky="ew")
        self.hint = tk.Label(foot, text=DEFAULT_HINT, anchor="w", justify="left", font=self.f["small"], fg=MUTED, bg=BG)
        self.hint.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        tk.Label(foot, text="Espace : PANIC   ·   ← → : phases   ·   F11 : plein écran   ·   Échap : quitter plein écran",
                 anchor="w", font=self.f["small"], fg=MUTED, bg=BG).grid(row=2, column=0, sticky="ew")
        foot.bind("<Configure>", lambda e: self.hint.configure(wraplength=max(200, e.width - 20)))

    def cycle_scale(self):
        keys = list(SCALES.keys())
        self.scale_idx = (self.scale_idx + 1) % len(keys)
        self.r.scale_name = keys[self.scale_idx]
        self.b_scale.configure(text=f"♯  {self.r.scale_name}")

    def cycle_root(self):
        self.root_idx = (self.root_idx + 1) % 12
        self.r.scale_root = self.root_idx
        self.b_root.configure(text=f"♩  Ton : {NOTE_NAMES[self.root_idx]}")

    def unlock_pedal(self):
        self.r.pedal_locked = False
        self.r.log("Pédale déverrouillée manuellement")

    def pick_replay(self):
        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        path = filedialog.askopenfilename(initialdir=RECORDINGS_DIR, filetypes=[("JSON", "*.json")])
        if path:
            self.r.start_replay(path)

    def show_help(self):
        messagebox.showinfo("Aide — Timbales", HELP_TEXT, parent=self.root)

    def toggle_fullscreen(self, _event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    def exit_fullscreen(self, _event=None):
        if self.fullscreen:
            self.fullscreen = False
            self.root.attributes("-fullscreen", False)

    # ---------- rafraîchissement ----------
    def refresh(self):
        if self.closing:
            return
        s = self.r.snapshot()
        now = time.time()
        cv = self.cv
        blink = int(now * 2) % 2 == 0

        for key, label in (("out", "OUT"), ("mps", "MPS"), ("choc", "CHOC")):
            name = s[f"{key}_name"]
            self.chips[key].configure(text=f"●  {label} · {name}" if name else f"●  {label} · absent",
                                      fg=OK if name else BAD)
        if s["recording"]:
            self.chips["state"].configure(text="●  REC", fg=BAD if blink else MUTED)
        elif s["playing"]:
            self.chips["state"].configure(text="▶  REPLAY", fg=ACC2)
        else:
            self.chips["state"].configure(text="■  PRÊT", fg=MUTED)

        for side in ("left", "right"):
            d, note = self.drum[side], s[side]
            ts, vel = s["hit"][side]
            t = max(0.0, 1 - (now - ts) / 0.4) * (0.35 + 0.65 * vel / 127)
            driven = s["pedal_target"] == side
            cv.itemconfig(d["oval"], fill=mix(DRUM, ACC, t), outline=ACC2 if driven else EDGE)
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
        x0, x1, y0, y1 = self.g
        raw = s["pedal_raw"]
        cv.coords(self.pedal_fill, x0, y0, x0 + ((x1 - x0) * raw / 127 if raw is not None else 0), y1)
        cv.itemconfig(self.pedal_fill, fill=ACC if s["pedal_locked"] else ACC2)

        lock_txt = "  ·  ⚿ VERROUILLÉE : ramène la pédale à 0" if s["pedal_locked"] else ""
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
        self._active(self.b_rec, s["recording"], BAD)

        self.status.configure(text=s["status"])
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