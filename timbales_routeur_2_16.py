#!/usr/bin/env python3
"""
Timbales Router 2.15 (UI 2.0) :
MPS-10 + Chocolate Plus (SINCO) -> loopMIDI (TimbalesLo / TimbalesHi) -> 2x Sforzando
"""
import argparse
import atexit
import collections
import json
import math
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
MUTE_LEFT_NOTE = 61
MUTE_RIGHT_NOTE = 63
LEFT_CH = 0
RIGHT_CH = 1

PEDAL_CC = 11
INVERT_PEDAL = False
PEDAL_DEADZONE = 5
PEDAL_MAX_STEPS = 7
BEND_RANGE_CHOICES = (2.0, 5.0, 7.0, 12.0)
NOTE_LEN_CHOICES = (0.5, 1.0, 2.0, 4.0, 8.0, None)  # None = ∞ (jusqu'à étouffé)
TUNING_CHOICES = (440.0, 442.0, 443.0, 415.0)
GAIN_MIN, GAIN_MAX, GAIN_STEP = 0.5, 1.5, 0.1
NOTE_LEN = 2.0
RANGE_LOW, RANGE_HIGH = 38, 57

DEFAULT_TONIC = 46       # Sib2
DEFAULT_INTERVAL = 7     # quinte
TONIC_PRESETS_ALL = list(range(RANGE_LOW, RANGE_HIGH + 1))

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

HARMONY_RULES = {
    "Libre": {"kind": "free", "value": None, "label": "Libre"},
    "Unisson": {"kind": "semi", "value": 0, "label": "Unisson (0)"},
    "Tierce min": {"kind": "semi", "value": 3, "label": "3ce min (+3)"},
    "Tierce maj": {"kind": "semi", "value": 4, "label": "3ce maj (+4)"},
    "Quarte": {"kind": "semi", "value": 5, "label": "4te (+5)"},
    "Quinte": {"kind": "semi", "value": 7, "label": "5te (+7)"},
    "Sixte": {"kind": "semi", "value": 9, "label": "6te (+9)"},
    "Octave": {"kind": "semi", "value": 12, "label": "Octave (+12)"},
    "3ce (gamme)": {"kind": "degree", "value": 2, "label": "3ce gamme"},
    "5te (gamme)": {"kind": "degree", "value": 4, "label": "5te gamme"},
}

DEFAULT_PRESETS = {
    "songs": {
        "Morceau exemple": [
            {"name": "Phase 1", "left": 46, "right": 53, "mode": "TONIC", "pedal_target": "right", "harmony_rule": "Quinte"},
            {"name": "Phase 2", "left": 48, "right": 55, "mode": "STEP", "pedal_target": "right", "harmony_rule": "Libre"},
        ]
    },
    "last_song": "Morceau exemple",
    "last_phase_index": 0,
}

DEFAULT_STATE = {
    "left": DEFAULT_TONIC,
    "right": DEFAULT_TONIC + DEFAULT_INTERVAL,
    "mode": "TONIC",
    "pedal_mode": "STEP",
    "pedal_target": "right",
    "bend_range": 2.0,
    "scale_name": "Chromatique",
    "scale_root": 0,
    "harmony_rule": "Libre",
    "lock_interval": False,
    "glide_on_step": False,
    "note_len": 2.0,
    "note_sustain": False,
    # v2.14 : diapason, compensation de résonance & gain G/D
    "ref_tuning_hz": 440.0,
    "tuning_apply_midi": False,
    # v2.15 : diapason envoyé par RPN (accord fin/coarse) plutôt que par pitch bend
    "tuning_rpn": True,
    "vel_resonance_comp": True,
    "gain_left": 1.0,
    "gain_right": 1.0,
    "out_lo_filter": "TimbalesLo",
    "out_hi_filter": "TimbalesHi",
    "mps_filter": "MPS",
    "choc_filter": "SINCO",
    "song": "Morceau exemple",
    "phase_index": 0,
    "pedal_pickup_enabled": False,
    "auto_export_mid": True,
    "mid_bpm": 120,
}


def note_name(n):
    return f"{NAMES[n % 12]}{n // 12 - 1}"


def interval_text(semi):
    sign = "+" if semi >= 0 else "−"
    name = INTERVAL_NAMES.get(abs(semi), "")
    return f"{sign}{abs(semi)} demi-ton{'s' if abs(semi) > 1 else ''}" + (f"  ·  {name}" if name else "")


def clamp(n, low=0, high=127):
    return max(low, min(high, n))


def tuning_offset_semitones(freq_hz):
    """Écart en demi-tons entre le diapason de référence et 440 Hz."""
    f = max(300.0, min(600.0, float(freq_hz)))
    return 12.0 * math.log2(f / 440.0)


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


def harmonize_pair(left, rule, scale_name, root, fallback_right=None):
    """Calcule (left_out, right_out) selon la règle d'harmonisation."""
    left_out = clamp(int(left), 24, 96)
    spec = HARMONY_RULES.get(rule)
    if not spec or spec["kind"] == "free":
        right_out = clamp(int(fallback_right if fallback_right is not None else left_out + DEFAULT_INTERVAL), 24, 96)
        return left_out, right_out

    if spec["kind"] == "semi":
        right_out = clamp(left_out + int(spec["value"]), 24, 96)
        return left_out, right_out

    deg_step = int(spec["value"])
    intervals = SCALES.get(scale_name)
    if not intervals:
        semi_map = {2: 4, 4: 7}
        right_out = clamp(left_out + semi_map.get(deg_step, DEFAULT_INTERVAL), 24, 96)
        return left_out, right_out

    allowed = [n for n in range(24, 97) if ((n - root) % 12) in intervals]
    if not allowed:
        return left_out, clamp(left_out + DEFAULT_INTERVAL, 24, 96)

    anchor = min(allowed, key=lambda n: abs(n - left_out))
    idx = allowed.index(anchor)
    target_idx = min(len(allowed) - 1, idx + deg_step)
    return left_out, allowed[target_idx]


def pedal_to_steps(cc_value):
    """Valeur CC -> nombre de crans (0..PEDAL_MAX_STEPS)."""
    if INVERT_PEDAL:
        cc_value = 127 - cc_value
    return clamp(int(round((cc_value / 127.0) * PEDAL_MAX_STEPS)), 0, PEDAL_MAX_STEPS)


def step_note(note, steps, scale_name, root):
    """Monte `note` de `steps` crans DANS la gamme (demi-tons si chromatique)."""
    n = clamp(int(note), 24, 96)
    for _ in range(max(0, int(steps))):
        n = snap_to_scale(n, 1, scale_name, root)
    return n


def pedal_to_bend_semitones(cc_value, bend_range):
    if INVERT_PEDAL:
        cc_value = 127 - cc_value
    norm = cc_value / 127.0
    return (norm * 2.0 - 1.0) * bend_range


def semi_to_pitchwheel(semi, bend_range):
    ratio = max(-1.0, min(1.0, semi / max(0.001, bend_range)))
    return max(-8192, min(8191, int(round(ratio * 8191))))


def rpn_messages(ch, rpn_msb, rpn_lsb, val_msb, val_lsb=None):
    """Séquence RPN complète (sélection, donnée, puis RPN null pour éviter les CC 6/38 parasites)."""
    seq = [(101, rpn_msb), (100, rpn_lsb), (6, val_msb)]
    if val_lsb is not None:
        seq.append((38, val_lsb))
    seq += [(101, 127), (100, 127)]
    return [mido.Message("control_change", channel=ch, control=c, value=clamp(int(v), 0, 127)) for c, v in seq]


def bend_range_messages(ch, bend_range):
    """RPN 0 : sensibilité du pitch bend (demi-tons + centièmes)."""
    semis = int(bend_range)
    cents = int(round((bend_range - semis) * 100))
    return rpn_messages(ch, 0, 0, semis, cents)


def tuning_messages(ch, semi):
    """RPN 2 (accord grossier, demi-tons) + RPN 1 (accord fin, +/-100 centièmes) pour un écart `semi`."""
    total_cents = semi * 100.0
    coarse = max(-24, min(24, int(round(total_cents / 100.0))))
    fine = max(-100.0, min(100.0, total_cents - coarse * 100.0))
    val14 = max(0, min(16383, 8192 + int(round(fine / 100.0 * 8192))))
    return (rpn_messages(ch, 0, 2, 64 + coarse)
            + rpn_messages(ch, 0, 1, val14 >> 7, val14 & 0x7F))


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


def export_events_to_mid(events, mid_path, bpm=120, bend_range=2.0, note_len=NOTE_LEN,
                         tuning_semi=0.0, tuning_rpn=True):
    """Convertit une liste d'événements JSON en fichier Standard MIDI (.mid) déterministe."""
    ticks_per_beat = 480
    tempo = mido.bpm2tempo(max(30, min(300, int(bpm))))
    sec_per_tick = tempo / 1_000_000.0 / ticks_per_beat

    mid = mido.MidiFile(ticks_per_beat=ticks_per_beat)
    track_left = mido.MidiTrack()
    track_right = mido.MidiTrack()
    mid.tracks.extend([track_left, track_right])

    track_left.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    track_left.append(mido.MetaMessage("track_name", name="Timbale Gauche", time=0))
    track_right.append(mido.MetaMessage("track_name", name="Timbale Droite", time=0))

    raw_msgs = {"left": [], "right": []}
    pending_off = {"left": {}, "right": {}}
    base_dur = 8.0 if note_len is None else max(0.05, float(note_len))

    # v2.15 : le .mid porte sa propre config synthé (plage de bend + diapason)
    for side, track, ch in (("left", track_left, LEFT_CH), ("right", track_right, RIGHT_CH)):
        for m in bend_range_messages(ch, bend_range):
            track.append(m)
        if tuning_rpn:
            for m in tuning_messages(ch, tuning_semi):
                track.append(m)
        elif abs(tuning_semi) > 1e-6:
            raw_msgs[side].append([0.0, "pitchwheel", ch, semi_to_pitchwheel(tuning_semi, bend_range), 0])

    for ev in events:
        t = max(0.0, float(ev.get("t", 0.0)))
        kind = ev.get("kind")
        side = ev.get("side", "left")
        if side not in ("left", "right"):
            side = "left"
        ch = LEFT_CH if side == "left" else RIGHT_CH

        if kind == "note_on":
            note = clamp(int(ev.get("note", DEFAULT_TONIC)))
            vel = clamp(int(ev.get("vel", 100)), 1, 127)
            dur = float(ev.get("dur", base_dur))
            dur = max(0.05, min(8.0, dur))
            prev = pending_off[side].get(note)
            if prev is not None and prev[0] > t:
                prev[0] = t
            raw_msgs[side].append([t, "note_on", ch, note, vel])
            off = [t + dur, "note_off", ch, note, 0]
            pending_off[side][note] = off
            raw_msgs[side].append(off)
        elif kind == "mute":
            for off in pending_off[side].values():
                if off[0] > t:
                    off[0] = t
            pending_off[side].clear()
        elif kind == "bend":
            if "pitch" in ev:
                pitch = max(-8192, min(8191, int(ev["pitch"])))
            else:
                pitch = semi_to_pitchwheel(float(ev.get("semi", 0.0)), bend_range)
            raw_msgs[side].append([t, "pitchwheel", ch, pitch, 0])

    def _finalize_track(track, items):
        prio = {"pitchwheel": 0, "note_off": 1, "note_on": 2}
        items.sort(key=lambda x: (x[0], prio.get(x[1], 9), x[3]))
        last_tick = 0
        for t_sec, kind, ch, a, b in items:
            tick = max(last_tick, int(round(t_sec / sec_per_tick)))
            delta = tick - last_tick
            last_tick = tick
            if kind == "note_on":
                track.append(mido.Message("note_on", channel=ch, note=a, velocity=b, time=delta))
            elif kind == "note_off":
                track.append(mido.Message("note_off", channel=ch, note=a, velocity=0, time=delta))
            elif kind == "pitchwheel":
                track.append(mido.Message("pitchwheel", channel=ch, pitch=a, time=delta))

    _finalize_track(track_left, raw_msgs["left"])
    _finalize_track(track_right, raw_msgs["right"])

    os.makedirs(os.path.dirname(os.path.abspath(mid_path)), exist_ok=True)
    tmp = f"{mid_path}.tmp"
    mid.save(tmp)
    os.replace(tmp, mid_path)
    return mid_path


def find_port(names, substring):
    if not substring or substring.lower() == "none":
        return None
    if substring in names:
        return substring
    low = substring.lower()
    for n in names:
        if low in n.lower():
            return n
    return None


class Router:
    def __init__(self, lo_filter=None, hi_filter=None, mps_filter=None, choc_filter=None, verbose=False):
        self.verbose = verbose
        self.lock = threading.RLock()
        self.running = True
        self.timers = {}
        self._sync_lock = threading.Lock()

        self.presets_data = load_json(PRESETS_PATH, DEFAULT_PRESETS)
        self.state = {**DEFAULT_STATE, **load_json(STATE_PATH, DEFAULT_STATE)}

        self.lo_filter = lo_filter if lo_filter is not None else self.state.get("out_lo_filter", "TimbalesLo")
        self.hi_filter = hi_filter if hi_filter is not None else self.state.get("out_hi_filter", "TimbalesHi")
        self.mps_filter = mps_filter if mps_filter is not None else self.state.get("mps_filter", "MPS")
        self.choc_filter = choc_filter if choc_filter is not None else self.state.get("choc_filter", "SINCO")

        self.left = clamp(int(self.state.get("left", DEFAULT_TONIC)), 24, 96)
        self.right = clamp(int(self.state.get("right", DEFAULT_TONIC + DEFAULT_INTERVAL)), 24, 96)
        self.mode = self.state.get("mode", "TONIC") if self.state.get("mode") in ("STEP", "TONIC") else "TONIC"
        self.pedal_mode = "STEP"
        self.pedal_target = self.state.get("pedal_target", "right")
        if self.pedal_target not in ("off", "left", "right"):
            self.pedal_target = "right"

        bend_cfg = float(self.state.get("bend_range", 2.0))
        self.bend_range = bend_cfg if bend_cfg in BEND_RANGE_CHOICES else 2.0

        self.scale_name = self.state.get("scale_name", "Chromatique")
        if self.scale_name not in SCALES:
            self.scale_name = "Chromatique"
        self.scale_root = int(self.state.get("scale_root", 0)) % 12

        self.harmony_rule = self.state.get("harmony_rule", "Libre")
        if self.harmony_rule not in HARMONY_RULES:
            self.harmony_rule = "Libre"

        self.lock_interval = bool(self.state.get("lock_interval", False))
        self.locked_interval = self.right - self.left
        self.glide_on_step = bool(self.state.get("glide_on_step", False))
        self.note_sustain = bool(self.state.get("note_sustain", False))
        nl_cfg = self.state.get("note_len", NOTE_LEN)
        self.note_len = None if nl_cfg is None else max(0.2, float(nl_cfg))

        # v2.14 : diapason, compensation de résonance & gain G/D
        t_cfg = float(self.state.get("ref_tuning_hz", 440.0))
        self.ref_tuning_hz = t_cfg if t_cfg in TUNING_CHOICES else 440.0
        self.tuning_apply_midi = bool(self.state.get("tuning_apply_midi", False))
        self.vel_resonance_comp = bool(self.state.get("vel_resonance_comp", True))
        self.tuning_rpn = bool(self.state.get("tuning_rpn", True))
        self.gain_left = round(max(GAIN_MIN, min(GAIN_MAX, float(self.state.get("gain_left", 1.0)))), 2)
        self.gain_right = round(max(GAIN_MIN, min(GAIN_MAX, float(self.state.get("gain_right", 1.0)))), 2)

        self.auto_export_mid = bool(self.state.get("auto_export_mid", True))
        self.mid_bpm = int(self.state.get("mid_bpm", 120))

        self.pedal_pickup_enabled = bool(self.state.get("pedal_pickup_enabled", False))
        self.pedal_locked = False
        self.pedal_raw = None
        self.pedal_interval = None
        self.pedal_steps = 0
        self.pedal_semi_offset = 0
        self.bend_semi = {"left": 0.0, "right": 0.0}
        self.sounding = {"left": set(), "right": set()}   # v2.15 : notes réellement en cours (pour note_off explicites)
        self.active_note = {"left": None, "right": None}
        self._glide_seq = {"left": 0, "right": 0}
        self.last_hit = {"left": (0.0, 0), "right": (0.0, 0)}
        self.last_mute = {"left": 0.0, "right": 0.0}

        self.out_lo = None
        self.out_lo_name = None
        self.out_hi = None
        self.out_hi_name = None
        self.mps_in = None
        self.mps_name = None
        self.choc_in = None
        self.choc_name = None

        self.recording = False
        self.record_start = 0.0
        self.recorded_events = []
        self.last_recording_path = None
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
        which = "lo" if msg.channel == LEFT_CH else "hi"
        with self.lock:
            port = self.out_lo if which == "lo" else self.out_hi
            if port is None:
                return
            try:
                port.send(msg)
            except Exception:
                self._close_port(which)

    def _close_port(self, which):
        with self.lock:
            if which == "lo" and self.out_lo is not None:
                try:
                    self.out_lo.close()
                except Exception:
                    pass
                self.out_lo = None
                self.out_lo_name = None
            elif which == "hi" and self.out_hi is not None:
                try:
                    self.out_hi.close()
                except Exception:
                    pass
                self.out_hi = None
                self.out_hi_name = None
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

    def set_port_filter(self, which, port_name):
        with self.lock:
            if which == "lo":
                self.lo_filter = port_name
                self.state["out_lo_filter"] = port_name
                self._close_port("lo")
            elif which == "hi":
                self.hi_filter = port_name
                self.state["out_hi_filter"] = port_name
                self._close_port("hi")
            elif which == "mps":
                self.mps_filter = port_name
                self.state["mps_filter"] = port_name
                self._close_port("mps")
            elif which == "choc":
                self.choc_filter = port_name
                self.state["choc_filter"] = port_name
                self._close_port("choc")
            save_json(STATE_PATH, self.state)
        self.sync_ports_once()
        self.log(f"Port {which.upper()} → {port_name or 'aucun'} (enregistré)")

    def _listen_loop(self, port, source):
        try:
            for msg in port:
                if not self.running:
                    break
                self.handle(msg, source)
        except Exception:
            with self.lock:
                current = {"mps": self.mps_in, "choc": self.choc_in}.get(source)
                if current is port:
                    self._close_port(source)
                    self.log(f"Port {source} déconnecté")

    def sync_ports_once(self):
        with self._sync_lock:
            return self._sync_ports_once()

    def _sync_ports_once(self):
        changed = False
        try:
            ins = mido.get_input_names()
            outs = mido.get_output_names()
        except Exception:
            return False

        target_lo = find_port(outs, self.lo_filter)
        target_hi = find_port(outs, self.hi_filter)
        if target_lo and target_lo == target_hi:
            if not getattr(self, "_warned_same", False):
                self._warned_same = True
                self.log(f"⚠ Lo et Hi pointent sur le même port ({target_lo}) : vérifie les filtres")
            target_hi = None
        else:
            self._warned_same = False

        if self.out_lo is None and target_lo:
            try:
                self.out_lo = mido.open_output(target_lo)
                self.out_lo_name = target_lo
                self._send_synth_setup(("left",))
                self._reset_all_bends_locked()
                changed = True
            except Exception:
                self.out_lo = None

        if self.out_hi is None and target_hi:
            try:
                self.out_hi = mido.open_output(target_hi)
                self.out_hi_name = target_hi
                self._send_synth_setup(("right",))
                self._reset_all_bends_locked()
                changed = True
            except Exception:
                self.out_hi = None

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
            self.log(f"Ports actifs : LO {self.out_lo_name or '—'} | HI {self.out_hi_name or '—'} | MPS: {self.mps_name or '—'} | CHOC: {self.choc_name or '—'}")
        return changed

    def hotplug_loop(self):
        while self.running:
            try:
                ins = set(mido.get_input_names())
                outs = set(mido.get_output_names())
                if self.out_lo_name and self.out_lo_name not in outs:
                    self._close_port("lo")
                if self.out_hi_name and self.out_hi_name not in outs:
                    self._close_port("hi")
                if self.mps_name and self.mps_name not in ins:
                    self._close_port("mps")
                if self.choc_name and self.choc_name not in ins:
                    self._close_port("choc")
            except Exception:
                pass
            self.sync_ports_once()
            time.sleep(1.5)

    def _channel_for(self, side):
        return LEFT_CH if side == "left" else RIGHT_CH

    def _tuning_offset_active(self):
        """Écart de diapason réellement envoyé au synthé (0 si repère visuel seul)."""
        if not self.tuning_apply_midi:
            return 0.0
        return tuning_offset_semitones(self.ref_tuning_hz)

    def _tuning_base_semi(self):
        """Base du pitch bend : 0 si le diapason passe par RPN (course pédale intacte)."""
        if self.tuning_rpn:
            return 0.0
        return self._tuning_offset_active()

    def _send_tuning_locked(self, sides=("left", "right")):
        semi = self._tuning_offset_active() if self.tuning_rpn else 0.0
        for side in sides:
            for m in tuning_messages(self._channel_for(side), semi):
                self._send(m)

    def _send_synth_setup(self, sides=("left", "right")):
        """Envoie au synthé la plage de pitch bend (RPN 0) et l'accord (RPN 1/2)."""
        with self.lock:
            for side in sides:
                for m in bend_range_messages(self._channel_for(side), self.bend_range):
                    self._send(m)
            self._send_tuning_locked(sides)

    def _recording_meta(self):
        return {
            "bend_range": float(self.bend_range),
            "tuning_semi": float(self._tuning_offset_active()),
            "tuning_rpn": bool(self.tuning_rpn),
            "ref_tuning_hz": float(self.ref_tuning_hz),
        }

    def _send_pitchwheel(self, side, semi):
        ch = self._channel_for(side)
        self.bend_semi[side] = semi
        self._send(mido.Message("pitchwheel", channel=ch, pitch=semi_to_pitchwheel(semi, self.bend_range)))

    def _reset_all_bends_locked(self):
        self._glide_seq["left"] += 1
        self._glide_seq["right"] += 1
        base = self._tuning_base_semi()
        self._send_pitchwheel("left", base)
        self._send_pitchwheel("right", base)

    def reset_bend_safety(self, force_step=False, lock_pedal=False):
        with self.lock:
            self._reset_all_bends_locked()
            self._send_tuning_locked()
            if force_step:
                self.pedal_mode = "STEP"
            self.pedal_steps = 0
            self.pedal_semi_offset = 0
            self.pedal_interval = None
            self.pedal_locked = bool(lock_pedal and self.pedal_pickup_enabled)
            self.log("Bend remis à 0" + (" · pédale verrouillée" if self.pedal_locked else ""))

    def cycle_bend_range(self):
        with self.lock:
            idx = BEND_RANGE_CHOICES.index(self.bend_range) if self.bend_range in BEND_RANGE_CHOICES else 0
            self.bend_range = BEND_RANGE_CHOICES[(idx + 1) % len(BEND_RANGE_CHOICES)]
            self.state["bend_range"] = self.bend_range
            self._send_synth_setup()
            if self.pedal_mode == "BEND" and self.pedal_target in ("left", "right") and self.pedal_raw is not None:
                val = 0 if self.pedal_raw <= PEDAL_DEADZONE else self.pedal_raw
                self._send_pitchwheel(self.pedal_target, self._tuning_base_semi() + pedal_to_bend_semitones(val, self.bend_range))
            else:
                self._reset_all_bends_locked()
            self.log(f"Amplitude Pitch Bend : ±{self.bend_range:.1f} st")

    # v2.14 : contrôles diapason, compensation de résonance et gain G/D
    def cycle_tuning(self):
        with self.lock:
            idx = TUNING_CHOICES.index(self.ref_tuning_hz) if self.ref_tuning_hz in TUNING_CHOICES else 0
            self.ref_tuning_hz = TUNING_CHOICES[(idx + 1) % len(TUNING_CHOICES)]
            self.state["ref_tuning_hz"] = self.ref_tuning_hz
            self._reset_all_bends_locked()
            self._send_tuning_locked()
            off = tuning_offset_semitones(self.ref_tuning_hz)
            mode_txt = "MIDI actif" if self.tuning_apply_midi else "repère seul"
            self.log(f"Diapason A = {self.ref_tuning_hz:.0f} Hz ({off:+.2f} st · {mode_txt})")

    def toggle_tuning_apply_midi(self):
        with self.lock:
            self.tuning_apply_midi = not self.tuning_apply_midi
            self.state["tuning_apply_midi"] = self.tuning_apply_midi
            self._reset_all_bends_locked()
            self._send_tuning_locked()
            self.log("Offset diapason MIDI : " + ("activé" if self.tuning_apply_midi else "repère visuel seul"))

    def toggle_tuning_rpn(self):
        with self.lock:
            self.tuning_rpn = not self.tuning_rpn
            self.state["tuning_rpn"] = self.tuning_rpn
            self._reset_all_bends_locked()
            self._send_tuning_locked()
            self.log("Accord diapason via " + ("RPN (accord fin/coarse)" if self.tuning_rpn else "pitch bend"))

    def toggle_vel_resonance_comp(self):
        with self.lock:
            self.vel_resonance_comp = not self.vel_resonance_comp
            self.state["vel_resonance_comp"] = self.vel_resonance_comp
            self.log("Compensation de résonance (vélocité) : " + ("activée" if self.vel_resonance_comp else "désactivée"))

    def adjust_gain(self, side, delta):
        with self.lock:
            if side == "left":
                self.gain_left = round(max(GAIN_MIN, min(GAIN_MAX, self.gain_left + delta)), 2)
                self.state["gain_left"] = self.gain_left
                self.log(f"Gain G : {self.gain_left:.1f}×")
            else:
                self.gain_right = round(max(GAIN_MIN, min(GAIN_MAX, self.gain_right + delta)), 2)
                self.state["gain_right"] = self.gain_right
                self.log(f"Gain D : {self.gain_right:.1f}×")

    def toggle_glide_on_step(self):
        with self.lock:
            self.glide_on_step = not self.glide_on_step
            self.state["glide_on_step"] = self.glide_on_step
            self.log("Glissando pédale sur changement PAS : " + ("activé" if self.glide_on_step else "désactivé"))

    def cycle_note_duration(self):
        with self.lock:
            cur = None if self.note_sustain else self.note_len
            idx = NOTE_LEN_CHOICES.index(cur) if cur in NOTE_LEN_CHOICES else 2
            nxt = NOTE_LEN_CHOICES[(idx + 1) % len(NOTE_LEN_CHOICES)]
            if nxt is None:
                self.note_sustain = True
                self.state["note_sustain"] = True
                self.log("Durée notes : ∞ (sustain jusqu'à étouffé)")
            else:
                self.note_sustain = False
                self.note_len = float(nxt)
                self.state["note_sustain"] = False
                self.state["note_len"] = self.note_len
                self.log(f"Durée notes : {self.note_len:.1f}s")

    def set_harmony_rule(self, rule):
        with self.lock:
            if rule not in HARMONY_RULES:
                return
            self.harmony_rule = rule
            self.state["harmony_rule"] = rule
            if rule != "Libre":
                self.left, self.right = harmonize_pair(
                    self.left, self.harmony_rule, self.scale_name, self.scale_root, fallback_right=self.right
                )
                self.lock_interval = True
                self.state["lock_interval"] = True
            self.locked_interval = self.right - self.left
            self.log(f"Harmonisation → {HARMONY_RULES[rule]['label']} ({note_name(self.left)} / {note_name(self.right)})")

    def toggle_lock_interval(self):
        with self.lock:
            self.lock_interval = not self.lock_interval
            self.state["lock_interval"] = self.lock_interval
            if self.lock_interval:
                self.locked_interval = self.right - self.left
                if self.harmony_rule != "Libre":
                    self.left, self.right = harmonize_pair(
                        self.left, self.harmony_rule, self.scale_name, self.scale_root, fallback_right=self.right
                    )
                self.log(f"Écart verrouillé ({self.locked_interval:+d} st · {HARMONY_RULES[self.harmony_rule]['label']})")
            else:
                self.log("Maintien d'écart désarmé (notes indépendantes)")

    def cycle_harmony_rule(self):
        keys = list(HARMONY_RULES.keys())
        idx = keys.index(self.harmony_rule) if self.harmony_rule in keys else 0
        self.set_harmony_rule(keys[(idx + 1) % len(keys)])

    def mute_side(self, side):
        with self.lock:
            ch = self._channel_for(side)
            self._glide_seq[side] += 1
            for (tch, note), (timer, _) in list(self.timers.items()):
                if tch == ch:
                    timer.cancel()
                    del self.timers[(tch, note)]
            # v2.15 : note_off explicites pour toutes les notes en cours (y compris en mode ∞)
            for note in sorted(self.sounding[side]):
                self._send(mido.Message("note_off", channel=ch, note=note, velocity=0))
            self.sounding[side].clear()
            self.active_note[side] = None
            self._send_pitchwheel(side, self._tuning_base_semi())
            self._send(mido.Message("control_change", channel=ch, control=123, value=0))
            self.last_mute[side] = time.time()
            self._record_event("mute", {"side": side})
            self.log(f"✋ ÉTOUFFÉ {'gauche' if side == 'left' else 'droite'}")

    def panic(self):
        with self.lock:
            for _key, (timer, _) in list(self.timers.items()):
                timer.cancel()
            self.timers.clear()
            for side in ("left", "right"):
                ch = self._channel_for(side)
                for note in sorted(self.sounding[side]):
                    self._send(mido.Message("note_off", channel=ch, note=note, velocity=0))
                self.sounding[side].clear()
            self.active_note = {"left": None, "right": None}
            for ch in (LEFT_CH, RIGHT_CH):
                self._send(mido.Message("control_change", channel=ch, control=120, value=0))  # all sound off
                self._send(mido.Message("control_change", channel=ch, control=123, value=0))  # all notes off
            self.last_mute["left"] = time.time()
            self.last_mute["right"] = time.time()
            self.reset_bend_safety(force_step=True, lock_pedal=False)
            self.log("PANIC : notes coupées + bend à 0")

    def _effective_notes_locked(self):
        """Notes effectives : la pédale STEP monte de N crans DANS la gamme, note par note."""
        left_eff = self.left
        right_eff = self.right
        steps = self.pedal_steps
        if self.pedal_mode == "STEP" and not self.pedal_locked and steps:
            if self.lock_interval:
                left_eff = step_note(self.left, steps, self.scale_name, self.scale_root)
                right_eff = step_note(self.right, steps, self.scale_name, self.scale_root)
            elif self.pedal_target == "left":
                left_eff = step_note(self.left, steps, self.scale_name, self.scale_root)
            elif self.pedal_target == "right":
                right_eff = step_note(self.right, steps, self.scale_name, self.scale_root)
        return left_eff, right_eff

    def _pedal_semi_locked(self):
        """Décalage en demi-tons réellement obtenu sur la note pilotée (affichage / enregistrement)."""
        left_eff, right_eff = self._effective_notes_locked()
        if self.pedal_target == "left":
            return left_eff - self.left
        return right_eff - self.right

    def _compute_note_duration_locked(self, side, vel):
        """Calcule la durée effective du note_off en tenant compte de la vélocité et des roulements."""
        if self.note_sustain or self.note_len is None:
            return None
        base = float(self.note_len)
        if not self.vel_resonance_comp:
            return base
        prev_ts, _ = self.last_hit.get(side, (0.0, 0))
        if prev_ts > 0.0 and (time.time() - prev_ts) < 0.18:
            # Roulement rapide : éviter l'accumulation ou les trous sur les coups faibles.
            return base
        norm = max(0.0, min(1.0, (vel - 1) / 126.0))
        factor = 0.65 + 0.70 * norm   # pp -> 0.65x, ff -> 1.35x
        return max(0.25, min(8.0, base * factor))

    def snapshot(self):
        with self.lock:
            left_eff, right_eff = self._effective_notes_locked()
            return {
                "mode": self.mode,
                "pedal_mode": self.pedal_mode,
                "left": self.left,
                "right": self.right,
                "left_eff": left_eff,
                "right_eff": right_eff,
                "pedal_target": self.pedal_target,
                "pedal_raw": self.pedal_raw,
                "pedal_interval": self.pedal_interval,
                "pedal_steps": self.pedal_steps,
                "pedal_semi_offset": self.pedal_semi_offset,
                "pedal_locked": self.pedal_locked,
                "bend_range": self.bend_range,
                "bend_semi": dict(self.bend_semi),
                "hit": dict(self.last_hit),
                "mute": dict(self.last_mute),
                "status": self.status,
                "recording": self.recording,
                "playing": self.playing,
                "lo_name": self.out_lo_name,
                "hi_name": self.out_hi_name,
                "mps_name": self.mps_name,
                "choc_name": self.choc_name,
                "scale_name": self.scale_name,
                "scale_root": self.scale_root,
                "harmony_rule": self.harmony_rule,
                "lock_interval": self.lock_interval,
                "glide_on_step": self.glide_on_step,
                "note_len": self.note_len,
                "note_sustain": self.note_sustain,
                "ref_tuning_hz": self.ref_tuning_hz,
                "tuning_apply_midi": self.tuning_apply_midi,
                "tuning_rpn": self.tuning_rpn,
                "vel_resonance_comp": self.vel_resonance_comp,
                "gain_left": self.gain_left,
                "gain_right": self.gain_right,
                "last_recording_path": self.last_recording_path,
                "song": self.state.get("song", ""),
                "phase_index": int(self.state.get("phase_index", 0)),
            }

    def set_mode(self, mode):
        with self.lock:
            self.mode = mode if mode in ("STEP", "TONIC") else "STEP"
            self.log("Mode " + ("TONIQUE (A-D = toniques)" if self.mode == "TONIC" else "PAS (A-D = ± demi-ton)"))

    def toggle_mode(self):
        self.set_mode("TONIC" if self.mode == "STEP" else "STEP")

    def set_pedal_target(self, target):
        with self.lock:
            self.pedal_target = target
            self.pedal_interval = None
            self.pedal_steps = 0
            self.pedal_semi_offset = 0
            self._reset_all_bends_locked()
            if self.pedal_mode == "BEND" and target in ("left", "right") and self.pedal_raw is not None:
                val = 0 if self.pedal_raw <= PEDAL_DEADZONE else self.pedal_raw
                self._send_pitchwheel(target, self._tuning_base_semi() + pedal_to_bend_semitones(val, self.bend_range))
            if target not in ("off", "left", "right"):
                target = self.pedal_target = "off"
            labels = {"off": "coupée", "left": "→ timbale gauche", "right": "→ timbale droite"}
            self.log(f"Pédale ({self.pedal_mode}) " + labels[target])

    def set_pedal_mode(self, pedal_mode):
        with self.lock:
            self._reset_all_bends_locked()
            self.pedal_mode = pedal_mode
            self.pedal_steps = 0
            self.pedal_semi_offset = 0
            self.pedal_interval = None
            if pedal_mode == "BEND":
                if self.pedal_target == "off":
                    self.pedal_target = "right"
                if self.pedal_raw is not None:
                    val = 0 if self.pedal_raw <= PEDAL_DEADZONE else self.pedal_raw
                    self._send_pitchwheel(self.pedal_target, self._tuning_base_semi() + pedal_to_bend_semitones(val, self.bend_range))
                self.log(f"Pédale → PITCH FIN ({self.pedal_target})")
            else:
                if self.pedal_raw is not None:
                    val = 0 if self.pedal_raw <= PEDAL_DEADZONE else self.pedal_raw
                    steps = pedal_to_steps(val)
                    self.pedal_interval = steps
                    self.pedal_steps = steps
                    self.pedal_semi_offset = self._pedal_semi_locked()
                self.log("Pédale → DEMI-TONS (crans 0..+7)")

    def set_fine_pitch_target(self, side):
        with self.lock:
            self.pedal_target = side
            self.pedal_mode = "BEND"
            self._reset_all_bends_locked()
            if self.pedal_raw is not None:
                val = 0 if self.pedal_raw <= PEDAL_DEADZONE else self.pedal_raw
                self._send_pitchwheel(side, self._tuning_base_semi() + pedal_to_bend_semitones(val, self.bend_range))
            label = f"GAUCHE (ch {LEFT_CH + 1})" if side == "left" else f"DROITE (ch {RIGHT_CH + 1})"
            self.log(f"Pitch fin actif → {label}")

    def _start_glide_locked(self, side, old_note, new_note):
        if not self.glide_on_step or self.pedal_mode == "BEND":
            return
        if old_note is None or old_note == new_note:
            return
        delta_semi = old_note - new_note
        if abs(delta_semi) > self.bend_range:
            return
        self._glide_seq[side] += 1
        seq = self._glide_seq[side]
        steps = 10
        duration = 0.16

        def _worker():
            for i in range(steps + 1):
                with self.lock:
                    if not self.running or self._glide_seq[side] != seq:
                        return
                    base = self._tuning_base_semi()
                    frac = 1.0 - (i / steps)
                    semi = base + delta_semi * frac
                    self._send_pitchwheel(side, semi)
                    if i == steps:
                        self._send_pitchwheel(side, base)
                time.sleep(duration / steps)

        threading.Thread(target=_worker, daemon=True).start()

    def step(self, side, d):
        with self.lock:
            old_left, old_right = self.left, self.right
            if self.mode == "TONIC" or self.lock_interval:
                if self.harmony_rule != "Libre":
                    anchor = self.left if side == "left" else clamp(self.right - (self.right - self.left), 24, 96)
                    new_anchor = snap_to_scale(anchor, d, self.scale_name, self.scale_root)
                    self.left, self.right = harmonize_pair(
                        new_anchor, self.harmony_rule, self.scale_name, self.scale_root, fallback_right=self.right
                    )
                    self.locked_interval = self.right - self.left
                else:
                    delta_pair = self.locked_interval if self.lock_interval else (self.right - self.left)
                    if side == "left":
                        new_left = snap_to_scale(self.left, d, self.scale_name, self.scale_root)
                        self.left = new_left
                        self.right = clamp(new_left + delta_pair, 24, 96)
                    else:
                        new_right = snap_to_scale(self.right, d, self.scale_name, self.scale_root)
                        self.right = new_right
                        self.left = clamp(new_right - delta_pair, 24, 96)
                tag = "TONIQUE" if self.mode == "TONIC" else "ÉCART LOCK"
                self.log(f"{tag} → {note_name(self.left)} / {note_name(self.right)}")
            else:
                if side == "left":
                    self.left = snap_to_scale(self.left, d, self.scale_name, self.scale_root)
                else:
                    self.right = snap_to_scale(self.right, d, self.scale_name, self.scale_root)
                self.locked_interval = self.right - self.left
                self.log(f"{'G' if side == 'left' else 'D'} → {note_name(self.left)} / {note_name(self.right)}")

            if self.mode == "STEP":
                if side == "left" and self.active_note["left"] is not None and self.left != old_left:
                    self._start_glide_locked("left", old_left, self.left)
                elif side == "right" and self.active_note["right"] is not None and self.right != old_right:
                    self._start_glide_locked("right", old_right, self.right)

    def set_tonic(self, note):
        with self.lock:
            if self.harmony_rule != "Libre":
                self.left, self.right = harmonize_pair(
                    note, self.harmony_rule, self.scale_name, self.scale_root, fallback_right=self.right
                )
            else:
                delta = self.locked_interval if self.lock_interval else (self.right - self.left)
                self.left = clamp(note, 24, 96)
                self.right = clamp(self.left + delta, 24, 96)
            self.locked_interval = self.right - self.left
            self._reset_all_bends_locked()
            self.pedal_steps = 0
            self.pedal_semi_offset = 0
            self.pedal_interval = None
            self.log(f"Tonique {note_name(self.left)} → droite {note_name(self.right)}")

    def reset(self):
        with self.lock:
            self.left, self.right = DEFAULT_TONIC, DEFAULT_TONIC + DEFAULT_INTERVAL
            if self.harmony_rule != "Libre":
                self.left, self.right = harmonize_pair(
                    self.left, self.harmony_rule, self.scale_name, self.scale_root, fallback_right=self.right
                )
            self.locked_interval = self.right - self.left
            self.reset_bend_safety(force_step=False, lock_pedal=False)
            self.log(f"Reset : {note_name(self.left)} / {note_name(self.right)}")

    def apply_phase(self, song, phase_index, lock_pedal=False):
        phases = self.presets_data.get("songs", {}).get(song, [])
        if not phases:
            return
        idx = max(0, min(len(phases) - 1, int(phase_index)))
        phase = phases[idx]
        with self.lock:
            rule = phase.get("harmony_rule", self.harmony_rule)
            if rule in HARMONY_RULES:
                self.harmony_rule = rule
            left_cfg = clamp(int(phase.get("left", self.left)), 24, 96)
            right_cfg = clamp(int(phase.get("right", self.right)), 24, 96)
            if self.harmony_rule != "Libre":
                self.left, self.right = harmonize_pair(
                    left_cfg, self.harmony_rule, self.scale_name, self.scale_root, fallback_right=right_cfg
                )
            else:
                self.left, self.right = left_cfg, right_cfg
            self.locked_interval = self.right - self.left
            if phase.get("mode") in ("STEP", "TONIC"):
                self.mode = phase["mode"]
            target = phase.get("pedal_target", self.pedal_target)
            self.pedal_target = target if target in ("off", "left", "right") else "right"
            if "ref_tuning_hz" in phase:
                tf = float(phase["ref_tuning_hz"])
                if tf in TUNING_CHOICES:
                    self.ref_tuning_hz = tf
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
                "mode": self.mode,
                "pedal_target": self.pedal_target,
                "harmony_rule": self.harmony_rule,
                "ref_tuning_hz": self.ref_tuning_hz,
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
            prev_raw = self.pedal_raw
            self.pedal_raw = raw_value

            if self.pedal_target == "off" and not self.lock_interval:
                self.log(f"Pédale CC {PEDAL_CC}={raw_value} (cible: coupée)")
                return

            if self.pedal_locked and self.pedal_pickup_enabled:
                if value == 0:
                    self.pedal_locked = False
                    self.log("Pédale accrochée à 0")
                return
            self.pedal_locked = False

            if self.pedal_mode == "BEND":
                base = self._tuning_base_semi()
                target = self.pedal_target if self.pedal_target in ("left", "right") else "right"
                other = "right" if target == "left" else "left"
                if abs(self.bend_semi[other] - base) > 1e-4:
                    self._send_pitchwheel(other, base)
                semi = base + pedal_to_bend_semitones(value, self.bend_range)
                self.bend_semi[target] = semi
                self._send_pitchwheel(target, semi)
                self._record_event("bend", {"side": target, "semi": semi,
                                            "pitch": semi_to_pitchwheel(semi, self.bend_range)})
                if prev_raw != raw_value:
                    self.log(f"Pitch fin {target} : {semi:+.2f} st (CC {raw_value})")
            else:
                steps = pedal_to_steps(value)
                self.pedal_interval = steps
                if steps != self.pedal_steps:
                    self.pedal_steps = steps
                    semi_off = self._pedal_semi_locked()
                    self.pedal_semi_offset = semi_off
                    self._record_event("pedal_step", {"steps": steps, "semi": semi_off})
                    lock_tag = " (écart maintenu)" if self.lock_interval else ""
                    self.log(f"Pédale STEP → +{steps} crans ({semi_off:+d} st, CC {raw_value}){lock_tag}")

    def short_press(self, i):
        if self.mode == "STEP":
            side, d = [("left", -1), ("left", 1), ("right", -1), ("right", 1)][i]
            self.step(side, d)
        else:
            presets = TONIC_PRESETS_ALL
            base_note = presets[i % len(presets)]
            if self.left != base_note:
                self.set_tonic(base_note)
            else:
                idx = presets.index(self.left) if self.left in presets else 0
                next_note = presets[(idx + 1) % len(presets)]
                self.set_tonic(next_note)

    def long_press(self, i):
        if i == 0:
            self.toggle_mode()
        elif i == 1:
            self.reset()
        elif i == 2:
            self.set_pedal_target("off" if self.pedal_target == "left" else "left")
        else:
            self.set_pedal_target("off" if self.pedal_target == "right" else "right")

    def dispatch_pc(self, pc):
        if self.verbose:
            self.log(f"PC {pc} (mode={self.mode}, pedal_mode={self.pedal_mode})")
        if 0 <= pc <= 3:
            self.short_press(pc)
        elif 4 <= pc <= 7:
            self.long_press(pc - 4)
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

    def play(self, ch, note, vel, dur=None):
        key = (ch, note)
        side = "left" if ch == LEFT_CH else "right"
        token = object()
        with self.lock:
            old = self.timers.pop(key, None)
            if old:
                old[0].cancel()
            if old or note in self.sounding[side]:
                self._send(mido.Message("note_off", channel=ch, note=note, velocity=0))
            self._send(mido.Message("note_on", channel=ch, note=note, velocity=vel))
            self.sounding[side].add(note)
            self.active_note[side] = note
            if dur is not None:
                timer = threading.Timer(dur, self._release, (key, side, token))
                timer.daemon = True
                self.timers[key] = (timer, token)
                timer.start()

    def _release(self, key, side, token):
        with self.lock:
            cur = self.timers.get(key)
            if cur and cur[1] is token:
                del self.timers[key]
                self._send(mido.Message("note_off", channel=key[0], note=key[1], velocity=0))
                self.sounding[side].discard(key[1])
                if self.active_note[side] == key[1]:
                    self.active_note[side] = None

    def hit(self, side, vel=100):
        with self.lock:
            left_eff, right_eff = self._effective_notes_locked()
            ch = LEFT_CH if side == "left" else RIGHT_CH
            note = left_eff if side == "left" else right_eff
            gain = self.gain_left if side == "left" else self.gain_right
            vel_adj = clamp(int(round(vel * gain)), 1, 127)
            dur = self._compute_note_duration_locked(side, vel_adj)
            self.play(ch, note, vel_adj, dur=dur)
            self.last_hit[side] = (time.time(), vel_adj)
            payload = {"side": side, "note": note, "vel": vel_adj}
            if dur is not None:
                payload["dur"] = round(dur, 3)
            self._record_event("note_on", payload)

    def handle(self, msg, source):
        if msg.type == "control_change":
            if msg.control == PEDAL_CC:
                self.on_pedal(msg.value)
            elif self.verbose:
                self.log(f"CC {msg.control}={msg.value} ({source})")
        elif msg.type == "program_change" and source == "choc":
            self.dispatch_pc(msg.program)
        elif msg.type == "note_on" and msg.velocity > 0 and source == "mps":
            if msg.note == LEFT_NOTE:
                self.hit("left", msg.velocity)
            elif msg.note == RIGHT_NOTE:
                self.hit("right", msg.velocity)
            elif msg.note == MUTE_LEFT_NOTE:
                self.mute_side("left")
            elif msg.note == MUTE_RIGHT_NOTE:
                self.mute_side("right")

    def export_recording_to_mid(self, json_path, mid_path=None):
        data = load_json(json_path, {"events": []})
        events = data.get("events", [])
        meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
        if not mid_path:
            base, _ = os.path.splitext(json_path)
            mid_path = f"{base}.mid"
        bpm = int(self.state.get("mid_bpm", self.mid_bpm))
        bend_range = float(meta.get("bend_range", self.bend_range))
        tuning_semi = float(meta.get("tuning_semi", self._tuning_offset_active()))
        tuning_rpn = bool(meta.get("tuning_rpn", self.tuning_rpn))
        dur = None if self.note_sustain else self.note_len
        export_events_to_mid(events, mid_path, bpm=bpm, bend_range=bend_range, note_len=dur,
                             tuning_semi=tuning_semi, tuning_rpn=tuning_rpn)
        return mid_path

    def _export_mid_async(self, json_path, events_snapshot, bpm, bend_range, dur,
                          tuning_semi=0.0, tuning_rpn=True):
        def _worker():
            try:
                base, _ = os.path.splitext(json_path)
                mid_path = f"{base}.mid"
                export_events_to_mid(events_snapshot, mid_path, bpm=bpm, bend_range=bend_range, note_len=dur,
                                     tuning_semi=tuning_semi, tuning_rpn=tuning_rpn)
                self.log(f"Enregistré + .MID : {os.path.basename(mid_path)}")
            except Exception as exc:
                self.log(f"Erreur export .MID : {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    def toggle_record(self):
        with self.lock:
            if not self.recording:
                self.recorded_events = []
                self.record_start = time.monotonic()
                self.recording = True
                self.log("Enregistrement démarré")
            else:
                self.recording = False
                events_copy = list(self.recorded_events)
                os.makedirs(RECORDINGS_DIR, exist_ok=True)
                path = os.path.join(RECORDINGS_DIR, f"session_{int(time.time())}.json")
                meta = self._recording_meta()
                save_json(path, {"events": events_copy, "meta": meta})
                self.last_recording_path = path
                if self.auto_export_mid:
                    dur = None if self.note_sustain else self.note_len
                    self.log(f"Enregistré : {os.path.basename(path)} (export .MID…)")
                    self._export_mid_async(path, events_copy, self.mid_bpm, meta["bend_range"], dur,
                                           meta["tuning_semi"], meta["tuning_rpn"])
                else:
                    self.log(f"Enregistré : {os.path.basename(path)}")

    def _replay_note(self, side, note, vel, dur):
        """Rejoue une note enregistrée telle quelle (note, vélocité déjà « gainée », durée)."""
        ch = self._channel_for(side)
        with self.lock:
            self.play(ch, note, vel, dur=dur)
            self.last_hit[side] = (time.time(), vel)

    def start_replay(self, path):
        if self.playing or not os.path.exists(path):
            return
        events = load_json(path, {"events": []}).get("events", [])
        if not events:
            return

        def _worker():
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
                        side = ev.get("side", "left")
                        if side not in ("left", "right"):
                            side = "left"
                        note = clamp(int(ev.get("note", DEFAULT_TONIC)))
                        vel = clamp(int(ev.get("vel", 100)), 1, 127)
                        dur = ev.get("dur")
                        self._replay_note(side, note, vel, None if dur is None else float(dur))
                    elif kind == "mute":
                        self.mute_side(ev["side"])
                    elif kind == "bend":
                        self._send_pitchwheel(ev["side"], float(ev["semi"]))
                    elif kind == "pedal_step":
                        with self.lock:
                            self.pedal_steps = int(ev.get("steps", 0))
                            self.pedal_semi_offset = int(ev.get("semi", 0))
                    elif kind == "phase":
                        self.apply_phase(ev["song"], int(ev["index"]), lock_pedal=False)
            finally:
                self._reset_all_bends_locked()
                self.pedal_steps = 0
                self.pedal_semi_offset = 0
                self.playing = False
                self.log("Replay terminé")

        self.playing = True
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
            self.state["bend_range"] = self.bend_range
            self.state["scale_name"] = self.scale_name
            self.state["scale_root"] = self.scale_root
            self.state["harmony_rule"] = self.harmony_rule
            self.state["lock_interval"] = self.lock_interval
            self.state["glide_on_step"] = self.glide_on_step
            self.state["note_len"] = self.note_len
            self.state["note_sustain"] = self.note_sustain
            self.state["ref_tuning_hz"] = self.ref_tuning_hz
            self.state["tuning_apply_midi"] = self.tuning_apply_midi
            self.state["tuning_rpn"] = self.tuning_rpn
            self.state["vel_resonance_comp"] = self.vel_resonance_comp
            self.state["gain_left"] = self.gain_left
            self.state["gain_right"] = self.gain_right
            self.state["auto_export_mid"] = self.auto_export_mid
            self.state["mid_bpm"] = self.mid_bpm
            self.state["out_lo_filter"] = self.lo_filter
            self.state["out_hi_filter"] = self.hi_filter
            self.state.pop("out_filter", None)
            self.state["mps_filter"] = self.mps_filter
            self.state["choc_filter"] = self.choc_filter
            self.state["pedal_pickup_enabled"] = self.pedal_pickup_enabled
            save_json(STATE_PATH, self.state)
            self.presets_data["last_song"] = self.state.get("song", "")
            self.presets_data["last_phase_index"] = int(self.state.get("phase_index", 0))
            save_json(PRESETS_PATH, self.presets_data)
            self._saved = True


# ======================================================================
#  IHM tkinter (UI 2.0 + nouveautés 2.14)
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
"""


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Flow(tk.Frame):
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
    BASE_W, BASE_H = 1120, 820
    UI_FONTS = ("btn", "lbl", "small", "title", "card", "status")

    def __init__(self, root, router):
        self.root, self.r = root, router
        root.title("Timbales 2.15 — MPS-10 / Chocolate (2x Sforzando)")
        root.configure(bg=BG)
        root.geometry(f"{self.BASE_W}x{self.BASE_H}")
        root.minsize(640, 740)
        self.closing = False
        self.fullscreen = False
        self.scale = 1.0
        self.buttons, self.flows, self.cards = [], [], []
        self._cols = 0
        self.g = (0, 1, 0, 1)
        self._make_fonts()

        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(2, weight=1, minsize=180)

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
        def _typing(e):
            return e.widget.winfo_class() in ("Spinbox", "Entry", "TEntry")
        root.bind("<space>", lambda e: None if _typing(e) else self.r.panic())
        root.bind("<Left>", lambda e: None if _typing(e) else self.go_phase(-1))
        root.bind("<Right>", lambda e: None if _typing(e) else self.go_phase(+1))

        self.refresh_combos()
        self.root.after_idle(self._reflow_cards)
        self.refresh()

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

    def _open_port_menu(self, event, which):
        menu = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=FG, activebackground=PANEL_HI, activeforeground=ACC)
        names = mido.get_output_names() if which in ("lo", "hi") else mido.get_input_names()
        for name in names:
            menu.add_command(label=name, command=lambda n=name: self.r.set_port_filter(which, n))
        menu.add_separator()
        menu.add_command(label="Désactiver (none)", command=lambda: self.r.set_port_filter(which, "none"))
        menu.tk_popup(event.x_root, event.y_root)

    def _build_header(self):
        head = tk.Frame(self.root, bg=BG)
        head.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 0))
        head.grid_columnconfigure(1, weight=1)
        tk.Label(head, text="♫  TIMBALES", font=self.f["title"], fg=ACC, bg=BG).grid(row=0, column=0, sticky="w", padx=(4, 12))
        fl = Flow(head, BG)
        fl.grid(row=0, column=1, sticky="ew")
        self.flows.append(fl)
        self.chips = {}
        for key, hint in (
            ("lo", "Clic gauche/droit : port de sortie de la timbale GAUCHE (→ Sforzando #1)."),
            ("hi", "Clic gauche/droit : port de sortie de la timbale DROITE (→ Sforzando #2)."),
            ("mps", "Clic gauche/droit : choisir le port d'entrée MPS-10."),
            ("choc", "Clic gauche/droit : choisir le port d'entrée Chocolate / SINCO."),
            ("tuning", "Diapason de référence courant."),
            ("state", "État courant de l'application."),
        ):
            lb = tk.Label(fl, text="", font=self.f["small"], fg=MUTED, bg=CARD, padx=8, pady=3,
                          highlightbackground=EDGE, highlightthickness=1)
            if key in ("lo", "hi", "mps", "choc"):
                lb.configure(cursor="hand2")
                lb.bind("<Button-1>", lambda e, k=key: self._open_port_menu(e, k))
                lb.bind("<Button-3>", lambda e, k=key: self._open_port_menu(e, k))
            lb.bind("<Enter>", lambda _e, h=hint: self.hint.configure(text="ⓘ  " + h))
            lb.bind("<Leave>", lambda _e: self.hint.configure(text=DEFAULT_HINT))
            fl.add(lb)
            self.chips[key] = lb
        hb = tk.Frame(head, bg=BG)
        hb.grid(row=0, column=2, sticky="e")
        for text, cmd, hint in (("?  Aide", self.show_help, "Affiche les raccourcis."),
                                ("⛶  Plein écran", self.toggle_fullscreen, "Bascule le plein écran (F11).")):
            b = tk.Button(hb, text=text, command=cmd, bg=BTN, fg=FG, activebackground=BTN_HI, activeforeground=FG,
                          relief="flat", bd=0, padx=10, pady=5, font=self.f["btn"], cursor="hand2", takefocus=0)
            b._base_bg, b._base_fg = BTN, FG
            b.bind("<Enter>", lambda _e, h=hint: self.hint.configure(text="ⓘ  " + h))
            b.bind("<Leave>", lambda _e: self.hint.configure(text=DEFAULT_HINT))
            b.pack(side="left", padx=2)
            self.buttons.append(b)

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
        self._btn(fl, "◀", lambda: self.go_phase(-1), "Phase précédente (←).")
        self._btn(fl, "▶", lambda: self.go_phase(+1), "Phase suivante (→).")
        self._btn(fl, "▣  Sauver", lambda: (self.r.save_current_phase(False), self.refresh_combos()), "Sauve la phase.")
        self._btn(fl, "＋  Phase", lambda: (self.r.save_current_phase(True), self.refresh_combos()), "Nouvelle phase.")
        self._btn(fl, "♪  Titre", self.new_song, "Nouveau morceau.")
        self._btn(fl, "✎  Renom.", self.rename_phase, "Renomme la phase.")
        self._btn(fl, "⇧  Export", self.export_setlist, "Exporte la setlist JSON.")
        self._btn(fl, "⇩  Import", self.import_setlist, "Importe une setlist JSON.")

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
            self.r.apply_phase(s, 0, lock_pedal=False)
            self.refresh_combos()

    def on_phase_change(self):
        s = self.song_var.get()
        phases = self.r.presets_data.get("songs", {}).get(s, [])
        val = self.phase_var.get()
        for i, _p in enumerate(phases):
            if val.startswith(f"{i + 1}:"):
                self.r.apply_phase(s, i, lock_pedal=False)
                break

    def go_phase(self, delta):
        s = self.r.state.get("song") or self.song_var.get()
        phases = self.r.presets_data.get("songs", {}).get(s, [])
        if not phases:
            return
        idx = max(0, min(len(phases) - 1, int(self.r.state.get("phase_index", 0)) + delta))
        self.r.apply_phase(s, idx, lock_pedal=False)
        self.refresh_combos()

    def new_song(self):
        name = simpledialog.askstring("Nouveau morceau", "Nom du morceau :", parent=self.root)
        if name and name.strip():
            songs = self.r.presets_data.setdefault("songs", {})
            songs.setdefault(name.strip(), [{
                "name": "Phase 1", "left": self.r.left, "right": self.r.right,
                "mode": self.r.mode, "pedal_target": self.r.pedal_target,
                "harmony_rule": self.r.harmony_rule,
                "ref_tuning_hz": self.r.ref_tuning_hz,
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

    def _build_controls(self):
        r = self.r
        self.cards_frame = tk.Frame(self.root, bg=BG)
        self.cards_frame.grid(row=3, column=0, sticky="ew", padx=10)
        self.cards_frame.bind("<Configure>", lambda _e: self._reflow_cards())

        card, fl = self._card(self.cards_frame, "♪  NOTES")
        self.cards.append(card)
        self.b_mode = self._btn(fl, "⇄  PAS / TONIQUE", r.toggle_mode, "Bascule PAS et TONIQUE.")
        self._btn(fl, "▼  G", lambda: r.step("left", -1), "Descend G.")
        self._btn(fl, "▲  G", lambda: r.step("left", 1), "Monte G.")
        self._btn(fl, "▼  D", lambda: r.step("right", -1), "Descend D.")
        self._btn(fl, "▲  D", lambda: r.step("right", 1), "Monte D.")
        self.b_glide = self._btn(fl, "∿  Gliss PAS", r.toggle_glide_on_step,
                                 "Glissando de pédale sur la note active lors d'un changement en mode PAS.")
        self.b_dur = self._btn(fl, "⏱  Durée", r.cycle_note_duration,
                               "Durée des notes (0.5s..8.0s ou ∞ jusqu'à étouffé).")

        card, fl = self._card(self.cards_frame, "♯  GAMME")
        self.cards.append(card)
        self.scale_idx = list(SCALES.keys()).index(r.scale_name)
        self.root_idx = r.scale_root
        self.b_scale = self._btn(fl, f"♯  {r.scale_name}", self.cycle_scale, "Change la gamme.")
        self.b_root = self._btn(fl, f"♩  Ton : {NOTE_NAMES[r.scale_root]}", self.cycle_root, "Tonique de la gamme.")
        self.b_harmony = self._btn(fl, f"⌘  {HARMONY_RULES[r.harmony_rule]['label']}", self.cycle_harmony,
                                   "Règle d'intervalle entre G et D.")
        self.b_lock_iv = self._btn(fl, "🔓  Écart libre", r.toggle_lock_interval,
                                    "Maintient l'écart choisi sur A/B/C/D et pédale STEP, ou le désarme.")

        card, fl = self._card(self.cards_frame, "●  ENREGISTREMENT")
        self.cards.append(card)
        self.b_rec = self._btn(fl, "●  Rec", r.toggle_record, "Enregistre (+ .MID auto).")
        self._btn(fl, "▶  Replay", self.pick_replay, "Rejoue un JSON.")
        self._btn(fl, "⇩  .MID", self.pick_export_mid, "Exporte un JSON en .MID.")
        self.b_automid = self._btn(fl, "AUTO .MID", self.toggle_auto_mid, "Export .MID auto.")
        self._btn(fl, "■  Stop", r.stop_replay, "Stop replay.")

        card, fl = self._card(self.cards_frame, "⇅  PÉDALE")
        self.cards.append(card)
        self._label(fl, "Cible")
        self.b_pedal = {
            "off": self._btn(fl, "⊘  Coupée", lambda: r.set_pedal_target("off"), "Pédale coupée."),
            "left": self._btn(fl, "◀  Gauche", lambda: r.set_pedal_target("left"), "Cible G."),
            "right": self._btn(fl, "Droite  ▶", lambda: r.set_pedal_target("right"), "Cible D."),
        }
        self._label(fl, "Mode")
        self.b_pmode = {
            "STEP": self._btn(fl, "♯  Demi-tons", lambda: r.set_pedal_mode("STEP"), "Crans STEP."),
            "BEND": self._btn(fl, "∿  Pitch fin", lambda: r.set_pedal_mode("BEND"), "Pitch fin."),
        }
        self.b_bend_range = self._btn(fl, f"±{r.bend_range:.1f} st", r.cycle_bend_range, "Amplitude Pitch Bend.")
        self.b_lock = self._btn(fl, "⚿  Déverr.", self.unlock_pedal, "Déverrouille la pédale.")

        # v2.14 : nouvelle carte Équilibre, Résonance & Diapason
        card, fl = self._card(self.cards_frame, "⚖  ÉQUILIBRE & DIAPASON")
        self.cards.append(card)
        self.b_tuning = self._btn(fl, f"A={r.ref_tuning_hz:.0f} Hz", r.cycle_tuning,
                                  "Cycle le diapason de référence (440 / 442 / 443 / 415 Hz).")
        self.b_tuning_midi = self._btn(fl, "Offset MIDI", r.toggle_tuning_apply_midi,
                                       "Envoie l'écart du diapason au synthé (sinon repère visuel seul).")
        self.b_tuning_rpn = self._btn(fl, "Accord : RPN", r.toggle_tuning_rpn,
                                      "Accord par RPN (laisse toute la course au pitch fin) ou par pitch bend si Sforzando ignore le RPN.")
        self.b_vel_comp = self._btn(fl, "≈  Rés. vél.", r.toggle_vel_resonance_comp,
                                    "Module la durée de résonance selon la vélocité (0.65× pp → 1.35× ff).")
        self._label(fl, "Gain G")
        self._btn(fl, "−", lambda: r.adjust_gain("left", -GAIN_STEP), "Baisse le gain MIDI gauche.")
        self.l_gain_l = self._label(fl, f"{r.gain_left:.1f}×", fg=FG)
        self._btn(fl, "＋", lambda: r.adjust_gain("left", +GAIN_STEP), "Monte le gain MIDI gauche.")
        self._label(fl, "Gain D")
        self._btn(fl, "−", lambda: r.adjust_gain("right", -GAIN_STEP), "Baisse le gain MIDI droite.")
        self.l_gain_r = self._label(fl, f"{r.gain_right:.1f}×", fg=FG)
        self._btn(fl, "＋", lambda: r.adjust_gain("right", +GAIN_STEP), "Monte le gain MIDI droite.")

        # v2.15 : sixième volet — essais, étouffés, reset et panic regroupés
        card, fl = self._card(self.cards_frame, "⚡  ACTIONS")
        self.cards.append(card)
        self._btn(fl, "♪  Test G", lambda: r.hit("left"), "Joue G.")
        self._btn(fl, "♪  Test D", lambda: r.hit("right"), "Joue D.")
        self._btn(fl, "✋ Ét. G", lambda: r.mute_side("left"), "Étouffe G.")
        self._btn(fl, "✋ Ét. D", lambda: r.mute_side("right"), "Étouffe D.")
        self._btn(fl, "⟲  Reset", r.reset, "Reset.")
        self._btn(fl, "⚠  PANIC", r.panic, "Coupe tout (Espace).", bg="#4a1c24", fg=BAD)

    def _reflow_cards(self):
        w = self.cards_frame.winfo_width()
        cols = 3 if w >= 1200 else (2 if w >= 560 else 1)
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
        if self.r.harmony_rule != "Libre":
            self.r.set_harmony_rule(self.r.harmony_rule)

    def cycle_root(self):
        self.root_idx = (self.root_idx + 1) % 12
        self.r.scale_root = self.root_idx
        self.b_root.configure(text=f"♩  Ton : {NOTE_NAMES[self.root_idx]}")
        if self.r.harmony_rule != "Libre":
            self.r.set_harmony_rule(self.r.harmony_rule)

    def cycle_harmony(self):
        self.r.cycle_harmony_rule()
        self.b_harmony.configure(text=f"⌘  {HARMONY_RULES[self.r.harmony_rule]['label']}")

    def toggle_auto_mid(self):
        self.r.auto_export_mid = not self.r.auto_export_mid
        self.r.state["auto_export_mid"] = self.r.auto_export_mid
        self.r.log("Export .MID auto : " + ("activé" if self.r.auto_export_mid else "désactivé"))

    def unlock_pedal(self):
        self.r.pedal_locked = False
        self.r.log("Pédale déverrouillée manuellement")

    def pick_replay(self):
        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        path = filedialog.askopenfilename(initialdir=RECORDINGS_DIR, filetypes=[("JSON", "*.json")])
        if path:
            self.r.start_replay(path)

    def pick_export_mid(self):
        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        init_file = self.r.last_recording_path or RECORDINGS_DIR
        path = filedialog.askopenfilename(
            initialdir=RECORDINGS_DIR,
            initialfile=os.path.basename(init_file) if os.path.isfile(init_file) else "",
            filetypes=[("JSON", "*.json")],
        )
        if not path:
            return
        default_mid = os.path.splitext(path)[0] + ".mid"
        out_path = filedialog.asksaveasfilename(
            defaultextension=".mid",
            filetypes=[("MIDI", "*.mid")],
            initialdir=RECORDINGS_DIR,
            initialfile=os.path.basename(default_mid),
        )
        if out_path:
            try:
                self.r.export_recording_to_mid(path, out_path)
                self.r.log(f"Export .MID réussi : {os.path.basename(out_path)}")
            except Exception as exc:
                messagebox.showerror("Export .MID", str(exc))

    def show_help(self):
        win = tk.Toplevel(self.root)
        win.title("Aide — Timbales 2.15")
        win.configure(bg=BG)
        win.geometry("540x240")
        win.transient(self.root)
        txt = tk.Text(win, bg=CARD, fg=FG, relief="flat", padx=14, pady=12, font=self.f["status"])
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        txt.insert("end", HELP_TEXT)
        txt.configure(state="disabled")
        win.bind("<Escape>", lambda _e: win.destroy())

    def toggle_fullscreen(self, _event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    def exit_fullscreen(self, _event=None):
        if self.fullscreen:
            self.fullscreen = False
            self.root.attributes("-fullscreen", False)

    def refresh(self):
        if self.closing:
            return
        s = self.r.snapshot()
        now = time.time()
        cv = self.cv
        blink = int(now * 2) % 2 == 0

        for key, label in (("lo", "G·LO"), ("hi", "D·HI"), ("mps", "MPS"), ("choc", "CHOC")):
            name = s[f"{key}_name"]
            self.chips[key].configure(text=f"●  {label} · {name}" if name else f"●  {label} · absent",
                                      fg=OK if name else BAD)
        self.chips["tuning"].configure(
            text=f"A={s['ref_tuning_hz']:.0f} Hz" + (" · MIDI" if s["tuning_apply_midi"] else ""),
            fg=ACC2 if s["ref_tuning_hz"] != 440.0 else MUTED,
        )
        if s["recording"]:
            self.chips["state"].configure(text="●  REC", fg=BAD if blink else MUTED)
        elif s["playing"]:
            self.chips["state"].configure(text="▶  REPLAY", fg=ACC2)
        else:
            self.chips["state"].configure(text="■  PRÊT", fg=MUTED)

        for side in ("left", "right"):
            d = self.drum[side]
            base_note = s[side]
            eff_note = s["left_eff"] if side == "left" else s["right_eff"]
            ts, vel = s["hit"][side]
            muted_now = (now - s["mute"][side]) < 0.45

            t = max(0.0, 1 - (now - ts) / 0.4) * (0.35 + 0.65 * vel / 127)
            driven = s["pedal_target"] == side
            fill = "#3b151c" if muted_now else mix(DRUM, ACC, t)
            cv.itemconfig(d["oval"], fill=fill, outline=ACC2 if driven else EDGE)

            out = eff_note < RANGE_LOW or eff_note > RANGE_HIGH
            bend = s["bend_semi"][side]
            off_txt = f" (+{s['pedal_steps']} crans)" if (eff_note != base_note and s["pedal_steps"]) else ""
            bend_txt = f"  ·  bend {bend:+.2f}" if abs(bend) > 0.01 else ""
            cv.itemconfig(d["name"], text=note_name(eff_note), fill=BAD if out else (BG if t > 0.5 else FG))
            cv.itemconfig(d["midi"], text=f"note {eff_note}{off_txt}{bend_txt}" + ("  (hors tessiture)" if out else ""),
                          fill=BG if t > 0.5 else MUTED)
            cv.itemconfig(d["title"], fill=BG if t > 0.5 else MUTED)

            if muted_now:
                badge = "✋ ÉTOUFFÉ"
            elif driven:
                badge = "◄ PITCH FIN ►" if s["pedal_mode"] == "BEND" else "◄ PÉDALE ►"
            else:
                badge = ""
            cv.itemconfig(d["badge"], text=badge, fill=BAD if muted_now else ACC2)

        cv.itemconfig(self.interval, text=interval_text(s["right_eff"] - s["left_eff"]).replace("  ·  ", "\n"))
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
                cv.itemconfig(self.pedal_text, text=f"pitch fin → {side} · {s['bend_semi'][s['pedal_target']]:+.2f} (±{s['bend_range']:.1f} st){lock_txt}")
            else:
                cran_txt = f"+{s['pedal_steps']} crans" if s["pedal_steps"] else "0 cran"
                cv.itemconfig(self.pedal_text, text=f"pédale → {side} · {cran_txt}{lock_txt}")

        self._active(self.b_mode, s["mode"] == "TONIC")
        self.b_mode.configure(text="⇄  TONIQUE" if s["mode"] == "TONIC" else "⇄  PAS / TONIQUE")
        self._active(self.b_glide, s["glide_on_step"], ACC2)
        dur_lbl = "∞ Ét." if s["note_sustain"] else f"{s['note_len']:.1f}s"
        self.b_dur.configure(text=f"⏱  {dur_lbl}")
        self._active(self.b_dur, s["note_sustain"], OK)
        self.b_harmony.configure(text=f"⌘  {HARMONY_RULES[s['harmony_rule']]['label']}")
        self._active(self.b_harmony, s["harmony_rule"] != "Libre", ACC2)
        self.b_lock_iv.configure(text="🔒  Écart LOCK" if s["lock_interval"] else "🔓  Écart libre")
        self._active(self.b_lock_iv, s["lock_interval"], ACC)
        self.b_bend_range.configure(text=f"±{s['bend_range']:.1f} st")
        self.b_tuning.configure(text=f"A={s['ref_tuning_hz']:.0f} Hz")
        self._active(self.b_tuning, s["ref_tuning_hz"] != 440.0, ACC2)
        self._active(self.b_tuning_midi, s["tuning_apply_midi"], ACC)
        self.b_tuning_rpn.configure(text="Accord : RPN" if s["tuning_rpn"] else "Accord : Bend")
        self._active(self.b_vel_comp, s["vel_resonance_comp"], OK)
        self.l_gain_l.configure(text=f"{s['gain_left']:.1f}×")
        self.l_gain_r.configure(text=f"{s['gain_right']:.1f}×")
        for p, b in self.b_pedal.items():
            self._active(b, s["pedal_target"] == p)
        for pm, b in self.b_pmode.items():
            self._active(b, s["pedal_mode"] == pm)
        self._active(self.b_lock, not s["pedal_locked"])
        self._active(self.b_rec, s["recording"], BAD)
        self._active(self.b_automid, self.r.auto_export_mid, OK)

        self.status.configure(text=s["status"])
        self.root.after(40, self.refresh)


def main():
    p = argparse.ArgumentParser(description="Routeur MIDI timbales 2.15 (2x Sforzando)")
    p.add_argument("--list", action="store_true")
    p.add_argument("--mps", default=None)
    p.add_argument("--choc", default=None)
    p.add_argument("--lo", default=None, help="port de sortie timbale gauche (défaut : TimbalesLo)")
    p.add_argument("--hi", default=None, help="port de sortie timbale droite (défaut : TimbalesHi)")
    p.add_argument("--no-gui", action="store_true")
    args = p.parse_args()

    if args.list:
        print("Entrées :", *mido.get_input_names(), sep="\n  ")
        print("Sorties :", *mido.get_output_names(), sep="\n  ")
        return 0

    router = Router(lo_filter=args.lo, hi_filter=args.hi, mps_filter=args.mps, choc_filter=args.choc, verbose=args.no_gui)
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
                router.panic()
                router.save_state()
                for w in ("lo", "hi", "mps", "choc"):
                    router._close_port(w)
                root.destroy()

            root.protocol("WM_DELETE_WINDOW", close)
            root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        router.running = False
        try:
            router.panic()
        except Exception:
            pass
        router.save_state()
        for w in ("lo", "hi", "mps", "choc"):
            router._close_port(w)
    return 0


if __name__ == "__main__":
    sys.exit(main())