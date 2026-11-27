"""Original music engine (Task 89): emotion se rule-based composition aur numpy synthesis.

Koi sample, SoundFont ya kisi aur ka gaana use nahi hota. Sab kuch music-theory rules (scale, chords,
tempo) aur ek seed se banta hai, is liye har video ka alag aur seed se dobara wahi. Kisi gulukar ya
mashhoor gaane ki nakal nahi. Aam chord progressions kabhi kabhi maujood gaanon se milti-julti lag sakti
hain, is liye Task 93 ki similarity jaanch zaroori hai.
"""
import hashlib
import itertools
import math
import random
import wave
from collections import namedtuple
from pathlib import Path

import numpy as np

from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_ledger as ledger
from app.services import shayari_text as text_mod

SR = 32000
MIN_SECONDS, MAX_SECONDS = 5.0, 300.0
ENGINE = "rule-based-synth-v1"
MUSIC_WAV = "shayari_music.wav"
MUSIC_MID = "shayari_music.mid"
MUSIC_JSON = "shayari_music.json"
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
KEY_CHOICES = (0, 2, 3, 5, 7, 9, 10)
VOICES = ("pad", "bass", "arp", "melody")
VOICE_CH = {"pad": 0, "bass": 1, "arp": 2, "melody": 3}
MIDI_PROGRAMS = (89, 32, 46, 73)  # warm pad, acoustic bass, harp, flute (GM, 0-based)
PEAK = 0.7

Note = namedtuple("Note", "start dur pitch vel voice")

SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
}
# Har mode ki sirf wo chords jo achhi lagti hain (diminished/augmented se bachte hain)
MODE_PROGS = {
    "major": ((0, 5, 3, 4), (0, 4, 5, 3), (0, 3, 4, 3), (0, 5, 1, 4)),
    "minor": ((0, 5, 2, 6), (0, 3, 5, 4), (0, 5, 3, 6), (0, 6, 5, 6)),
    "dorian": ((0, 3, 6, 3), (0, 6, 3, 0), (0, 1, 3, 0), (0, 3, 0, 6)),
    "lydian": ((0, 1, 0, 4), (0, 4, 5, 0), (0, 5, 1, 0)),
    "mixolydian": ((0, 6, 3, 0), (0, 3, 6, 3), (0, 5, 3, 6)),
    "phrygian": ((0, 1, 0, 5), (0, 5, 6, 0), (0, 3, 5, 1)),
    "harmonic_minor": ((0, 5, 3, 4), (0, 3, 4, 0), (0, 5, 0, 4)),
}
ARP_PATTERNS = ((0, 1, 2, 3, 2, 1), (0, 2, 1, 3, 1, 2), (0, 1, 2, 1, 3, 2), (2, 1, 0, 1, 2, 3))

PROFILES = {
    "romantic": dict(scales=("major", "lydian"), bpm=72, arp=0.5, melody=0.55, pad=1.0, bass=0.8,
                     arp_level=0.8, mel_level=0.9, reverb=0.40, chord_bars=1, bright=0.9),
    "heartbreak": dict(scales=("harmonic_minor", "minor"), bpm=62, arp=1.0, melody=0.45, pad=1.1, bass=0.9,
                       arp_level=0.7, mel_level=0.9, reverb=0.50, chord_bars=1, bright=0.7),
    "sad": dict(scales=("minor", "dorian"), bpm=58, arp=1.0, melody=0.40, pad=1.1, bass=0.9,
                arp_level=0.6, mel_level=0.8, reverb=0.50, chord_bars=1, bright=0.6),
    "motivational": dict(scales=("major", "mixolydian"), bpm=96, arp=0.5, melody=0.70, pad=0.9, bass=1.0,
                         arp_level=0.9, mel_level=1.0, reverb=0.25, chord_bars=1, bright=1.1),
    "spiritual": dict(scales=("dorian", "mixolydian"), bpm=54, arp=2.0, melody=0.35, pad=1.2, bass=0.9,
                      arp_level=0.6, mel_level=0.8, reverb=0.60, chord_bars=2, bright=0.8,
                      prog_override=(0, 0, 3, 0)),
    "nostalgic": dict(scales=("dorian", "major"), bpm=66, arp=1.0, melody=0.50, pad=1.0, bass=0.8,
                      arp_level=0.7, mel_level=0.9, reverb=0.45, chord_bars=1, bright=0.75),
    "joyful": dict(scales=("major", "lydian"), bpm=104, arp=0.5, melody=0.75, pad=0.8, bass=0.9,
                   arp_level=1.0, mel_level=1.0, reverb=0.20, chord_bars=1, bright=1.2),
    "philosophical": dict(scales=("dorian", "phrygian"), bpm=60, arp=1.0, melody=0.40, pad=1.1, bass=0.9,
                          arp_level=0.6, mel_level=0.8, reverb=0.55, chord_bars=1, bright=0.7),
    "patriotic": dict(scales=("major", "mixolydian"), bpm=84, arp=0.5, melody=0.60, pad=1.0, bass=1.0,
                      arp_level=0.8, mel_level=1.0, reverb=0.30, chord_bars=1, bright=1.0),
    "neutral": dict(scales=("major", "dorian"), bpm=70, arp=1.0, melody=0.45, pad=1.0, bass=0.8,
                    arp_level=0.7, mel_level=0.8, reverb=0.35, chord_bars=1, bright=0.9),
}


def derive_seed(text, emotion, salt="") -> int:
    digest = hashlib.sha256(("%s|%s|%s" % (text, emotion, salt)).encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def scale_pitch(base, scale, degree) -> int:
    octave, idx = divmod(int(degree), 7)
    return int(base + scale[idx] + 12 * octave)


def _voice_lead(prev, triad):
    """Naye chord ki notes ko pichle chord ke sab se qareeb octave mein rakhna (smooth badlav)."""
    best, best_cost = None, 1e9
    for perm in itertools.permutations(triad):
        cand, cost = [], 0
        for p_prev, n in zip(prev, perm):
            pc = n % 12
            k = round((p_prev - pc) / 12.0)
            note = int(pc + 12 * k)
            cand.append(note)
            cost += abs(note - p_prev)
        if cost < best_cost:
            best, best_cost = cand, cost
    return sorted(best)


def compose(emotion, intensity, seconds, seed, melodic=False) -> dict:
    prof = dict(PROFILES.get(emotion, PROFILES["neutral"]))
    if melodic:
        prof["melody"] = max(prof["melody"], 0.85)
        prof["mel_level"] = min(1.3, prof["mel_level"] * 1.25)
    rng = random.Random(int(seed))
    mode = rng.choice(prof["scales"])
    scale = SCALES[mode]
    root_pc = rng.choice(KEY_CHOICES)
    base = 48 + root_pc
    try:
        level = int(intensity)
    except (TypeError, ValueError):
        level = 5
    level = max(1, min(10, level))
    loud = 0.8 + 0.04 * level
    bpm = int(round(prof["bpm"] * (0.92 + 0.016 * level)))
    prog = tuple(prof.get("prog_override") or rng.choice(MODE_PROGS[mode]))
    pattern = rng.choice(ARP_PATTERNS)
    chord_len = 4 * prof["chord_bars"]
    beats_total = max(chord_len, int(math.ceil(float(seconds) * bpm / 60.0)))
    n_chords = int(math.ceil(beats_total / float(chord_len)))

    notes = []
    prev = None
    m_deg = 4
    for c in range(n_chords):
        deg = prog[c % len(prog)]
        start = c * chord_len
        triad = [scale_pitch(base + 12, scale, deg + off) for off in (0, 2, 4)]
        voicing = triad if prev is None else _voice_lead(prev, triad)
        while min(voicing) < 55:
            voicing = [n + 12 for n in voicing]
        while max(voicing) > 79:
            voicing = [n - 12 for n in voicing]
        prev = voicing
        for n in voicing:
            notes.append(Note(float(start), float(chord_len), int(n), 0.6 * prof["pad"], "pad"))
        notes.append(Note(float(start), float(chord_len), scale_pitch(base, scale, deg), 0.7 * prof["bass"], "bass"))

        if prof["arp"] > 0:
            arp_notes = [voicing[0], voicing[1], voicing[2], voicing[0] + 12, voicing[1] + 12]
            step = float(prof["arp"])
            k, t = 0, 0.0
            while t < chord_len - 1e-6:
                vel = (0.75 if k % 4 == 0 else 0.5) * prof["arp_level"] * loud * (0.9 + 0.2 * rng.random())
                notes.append(Note(start + t, step * 1.6, int(arp_notes[pattern[k % len(pattern)]]), vel, "arp"))
                t += step
                k += 1

        t = 0.0
        while t < chord_len - 1e-6:
            dur = min(rng.choice((1.0, 1.0, 2.0)), chord_len - t)
            play = (t == 0.0 and rng.random() < 0.85) or rng.random() < prof["melody"]
            if play:
                if t == 0.0:
                    tones = [d + 7 * o for d in sorted({deg % 7, (deg + 2) % 7, (deg + 4) % 7})
                             for o in (0, 1) if d + 7 * o <= 8]
                    m_deg = min(tones, key=lambda d: (abs(d - m_deg), rng.random()))
                else:
                    m_deg = max(0, min(8, m_deg + rng.choice((-2, -1, -1, 0, 1, 1, 2))))
                vel = (0.55 + 0.3 * rng.random()) * prof["mel_level"] * loud
                notes.append(Note(start + t, dur, scale_pitch(base + 24, scale, m_deg), vel, "melody"))
            t += dur
    return {"emotion": emotion, "mode": mode, "root_pc": root_pc, "base": base, "bpm": bpm,
            "progression": list(prog), "beats": beats_total, "notes": notes}


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _time(seconds, sr):
    return np.arange(max(1, int(seconds * sr)), dtype=np.float64) / sr


def _voice_pad(freq, dur, sr, vel, bright):
    total = dur + 1.2
    t = _time(total, sr)
    env = _smooth(t / 0.9) * _smooth(1.0 - (t - dur) / 1.2)
    sig = np.zeros_like(t)
    drift = 0.02 * np.sin(2 * np.pi * 0.25 * t)
    for detune in (0.9985, 1.0015):
        for k, a in ((1, 1.0), (2, 0.30), (3, 0.14), (4, 0.06)):
            sig += a * (bright ** (k - 1)) * np.sin(2 * np.pi * freq * detune * k * t + drift)
    return (0.10 * vel * env * sig).astype(np.float32)


def _voice_bass(freq, dur, sr, vel):
    total = dur + 0.5
    t = _time(total, sr)
    env = _smooth(t / 0.12) * _smooth(1.0 - (t - dur) / 0.5)
    sig = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t)
    return (0.30 * vel * env * sig).astype(np.float32)


def _voice_pluck(freq, dur, sr, vel, bright):
    ring = min(max(dur, 1.2), 3.2)
    t = _time(ring, sr)
    base_decay = 1.3 + (1.0 - bright) * 1.0
    sig = np.zeros_like(t)
    for k in range(1, 7):
        if freq * k > 0.45 * sr:
            break
        sig += (1.0 / (k ** 1.1)) * np.exp(-t * base_decay * (1 + 0.8 * (k - 1))) * np.sin(2 * np.pi * freq * k * t)
    env = (1.0 - np.exp(-t / 0.004)) * np.clip((ring - t) / 0.05, 0.0, 1.0)
    return (0.12 * vel * env * sig).astype(np.float32)


def _voice_melody(freq, dur, sr, vel):
    total = dur + 0.35
    t = _time(total, sr)
    vib = 0.5 * _smooth((t - 0.25) / 0.5)
    phase = 2 * np.pi * freq * t + vib * np.sin(2 * np.pi * 5.0 * t)
    sig = np.sin(phase) + 0.35 * np.sin(2 * phase) + 0.12 * np.sin(3 * phase)
    env = _smooth(t / 0.06) * np.exp(-t * 0.35) * _smooth(1.0 - (t - dur) / 0.35)
    return (0.16 * vel * env * sig).astype(np.float32)


def _reverb(dry, sr, wet_seconds, seed):
    rng = np.random.default_rng(int(seed) % (2 ** 32))
    ir_len = max(16, int(wet_seconds * sr))
    t = np.arange(ir_len) / sr
    kernel = np.array([0.25, 0.5, 0.25], dtype=np.float32)
    n = len(dry) + ir_len - 1
    size = 1 << (n - 1).bit_length()
    spec = np.fft.rfft(dry, size)
    outs = []
    for _ in range(2):
        ir = (rng.standard_normal(ir_len) * np.exp(-t * (6.9 / wet_seconds))).astype(np.float32)
        ir = np.convolve(ir, kernel, mode="same")
        ir /= float(np.sqrt(np.sum(ir ** 2))) or 1.0
        wet = np.fft.irfft(spec * np.fft.rfft(ir, size), size)[: len(dry)]
        outs.append(wet.astype(np.float32))
    return outs[0], outs[1]


def synthesize(comp, seconds, seed, sr=SR):
    """Composition ko stereo float32 audio (shape (n, 2)) mein badalna."""
    prof = PROFILES.get(comp["emotion"], PROFILES["neutral"])
    spb = 60.0 / comp["bpm"]
    n = int(float(seconds) * sr)
    dry = np.zeros(n, dtype=np.float32)
    for ev in comp["notes"]:
        i0 = int(ev.start * spb * sr)
        if i0 >= n:
            continue
        freq = 440.0 * 2 ** ((ev.pitch - 69) / 12.0)
        dur = ev.dur * spb
        if ev.voice == "pad":
            w = _voice_pad(freq, dur, sr, ev.vel, prof["bright"])
        elif ev.voice == "bass":
            w = _voice_bass(freq, dur, sr, ev.vel)
        elif ev.voice == "arp":
            w = _voice_pluck(freq, dur, sr, ev.vel, prof["bright"])
        else:
            w = _voice_melody(freq, dur, sr, ev.vel)
        i1 = min(n, i0 + len(w))
        dry[i0:i1] += w[: i1 - i0]
    wet_l, wet_r = _reverb(dry, sr, 1.6 + 2.0 * prof["reverb"], seed)
    mix = prof["reverb"]
    out = np.stack([dry + mix * wet_l, dry + mix * wet_r], axis=1).astype(np.float32)
    fi = max(1, int(min(1.5, seconds / 4.0) * sr))
    fo = max(1, int(min(2.5, seconds / 3.0) * sr))
    env = np.ones(n, dtype=np.float32)
    env[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32) ** 2
    env[n - fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 2
    out *= env[:, None]
    peak = float(np.max(np.abs(out)))
    if peak > 0:
        out *= PEAK / peak
    return out


def write_wav(path, audio, sr=SR) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return p


def _vlq(n) -> bytes:
    n = int(n)
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def write_midi(path, notes, bpm, tpq=480) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    track = bytearray()
    track += b"\x00\xff\x51\x03" + int(60_000_000 / bpm).to_bytes(3, "big")
    for ch, prog in enumerate(MIDI_PROGRAMS):
        track += b"\x00" + bytes([0xC0 | ch, prog])
    msgs = []
    for ev in notes:
        ch = VOICE_CH[ev.voice]
        on = int(round(ev.start * tpq))
        off = on + max(1, int(round(ev.dur * tpq)))
        vel = int(max(0.05, min(1.0, ev.vel)) * 100)
        pitch = max(0, min(127, int(ev.pitch)))
        msgs.append((on, 1, bytes([0x90 | ch, pitch, vel])))
        msgs.append((off, 0, bytes([0x80 | ch, pitch, 0])))
    msgs.sort(key=lambda m: (m[0], m[1]))
    last = 0
    for tick, _, data in msgs:
        track += _vlq(tick - last) + data
        last = tick
    track += b"\x00\xff\x2f\x00"
    header = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") + int(tpq).to_bytes(2, "big")
    p.write_bytes(header + b"MTrk" + len(track).to_bytes(4, "big") + bytes(track))
    return p


def generate_music(poem, analysis, out_dir, *, seconds, seed=None, salt="", emotion=None, melodic=False,
                   db_path=None, video_id=None, run_dir=None) -> dict:
    """Is video ka original instrumental. salt mein run folder ka naam dein taake ek hi shayari ke
    do videos ka music alag ho."""
    poem = text_mod.assert_ready(poem)
    secs = float(seconds)
    if not (MIN_SECONDS <= secs <= MAX_SECONDS):
        raise ValueError("Music ki duration %.0f se %.0f second ke beech honi chahiye" % (MIN_SECONDS, MAX_SECONDS))
    a = analysis or {}
    em = emo.normalize_emotion(emotion or a.get("overall_emotion"))
    try:
        intensity = int(a.get("intensity") or 5)
    except (TypeError, ValueError):
        intensity = 5
    used_seed = int(seed) if seed is not None else derive_seed(poem.get("text", ""), em, salt)
    comp = compose(em, intensity, secs, used_seed, melodic=melodic)
    audio = synthesize(comp, secs, used_seed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    wav = write_wav(out / MUSIC_WAV, audio)
    mid = write_midi(out / MUSIC_MID, comp["notes"], comp["bpm"])
    counts = {v: sum(1 for n in comp["notes"] if n.voice == v) for v in VOICES}
    report = {
        "engine": ENGINE, "emotion": em, "intensity": intensity, "seed": used_seed, "seconds": round(secs, 2),
        "mode": comp["mode"], "key": "%s %s" % (NOTE_NAMES[comp["root_pc"]], comp["mode"]),
        "bpm": comp["bpm"], "progression": comp["progression"], "notes_by_voice": counts,
        "files": {"audio": str(wav), "midi": str(mid)},
        "notes": ["Original generated output (apna code, koi sample nahi).",
                  "Aam chord progressions mojood gaanon se milti lag sakti hain: Task 93 ki similarity jaanch karein."],
    }
    core.write_json(out / MUSIC_JSON, report)
    if db_path:
        ledger.record_asset(
            db_path, "music", MUSIC_WAV, "shayari_music.py (own rule-based generator)",
            "Original generated output (own code, no samples or third-party recordings)",
            video_id=video_id, run_dir=run_dir, model=ENGINE, prompt="emotion=%s; seed=%s" % (em, used_seed),
            params={"mode": comp["mode"], "bpm": comp["bpm"], "progression": comp["progression"]},
            seed=used_seed, path=wav, notes="MIDI file: %s" % mid.name)
    return report
