"""Audio fingerprint (Task 93): music ka pitch-class sequence aur apni purani videos se muqabla.
Transposed copy bhi pakadta hai. Sirf apni library ke khilaf, kisi mashhoor gaane ke khilaf nahi."""
import wave
from pathlib import Path

import numpy as np

HOP = 0.5
MAX_SECONDS = 120
MIN_FRAMES = 8
MAX_SHIFT = 2
AUDIO_WARN = 0.75
AUDIO_BLOCK = 0.90


def _read_mono(path):
    with wave.open(str(path), "rb") as w:
        sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width != 2:
        raise ValueError("sirf 16-bit WAV")
    data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        data = data[: len(data) // ch * ch].reshape(-1, ch).mean(axis=1)
    return data, sr


def fingerprint(path, hop=HOP):
    """Har hop ka sab se zordar pitch class (0-11), khamoshi ke liye -1. File na mile/kharab ho to None."""
    try:
        if not Path(path).is_file():
            return None
        data, sr = _read_mono(path)
    except (OSError, ValueError, EOFError, wave.Error):
        return None
    data = data[: int(MAX_SECONDS * sr)]
    n = int(hop * sr)
    if n < 64 or len(data) < n:
        return None
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    mask = (freqs >= 55) & (freqs <= 2000)
    pcs = np.round(12 * np.log2(freqs[mask] / 440.0) + 69).astype(int) % 12
    win = np.hanning(n)
    seq = []
    for i in range(len(data) // n):
        mag = np.abs(np.fft.rfft(data[i * n:(i + 1) * n] * win))[mask]
        chroma = np.bincount(pcs, weights=mag, minlength=12)
        seq.append(int(np.argmax(chroma)) if chroma.sum() > 1e-6 else -1)
    return np.array(seq)


def similarity(a, b) -> float:
    """0 se 1: kitne frames ka dominant pitch barabar hai (transposition aur chhote time shift ke saath)."""
    if a is None or b is None:
        return 0.0
    best = 0.0
    for shift in range(-MAX_SHIFT, MAX_SHIFT + 1):
        x = a[shift:] if shift >= 0 else a
        y = b if shift >= 0 else b[-shift:]
        m = min(len(x), len(y))
        if m < MIN_FRAMES:
            continue
        x, y = x[:m], y[:m]
        valid = (x >= 0) & (y >= 0)
        if valid.sum() < MIN_FRAMES:
            continue
        for k in range(12):
            score = float(np.mean(x[valid] == (y[valid] + k) % 12))
            best = max(best, score)
    return round(best, 3)