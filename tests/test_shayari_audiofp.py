import wave

import numpy as np

from app.services import shayari_audiofp as afp

SR = 32000


def _wav(path, pcs, base=261.63, sec=0.5):
    t = np.arange(int(SR * sec)) / SR
    audio = np.concatenate([0.5 * np.sin(2 * np.pi * base * 2 ** (p / 12.0) * t) for p in pcs])
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((audio * 32767).astype("<i2").tobytes())
    return path


A = [0, 4, 7, 2, 5, 9, 11, 1] * 3
C = [1, 1, 6, 6, 3, 3, 10, 10, 8, 8, 0, 0] * 2


def test_same_and_transposed_are_detected(tmp_path):
    fa = afp.fingerprint(_wav(tmp_path / "a.wav", A))
    assert afp.similarity(fa, fa) == 1.0
    fb = afp.fingerprint(_wav(tmp_path / "b.wav", [(p + 2) % 12 for p in A]))
    assert afp.similarity(fa, fb) >= afp.AUDIO_BLOCK


def test_different_tune_is_low(tmp_path):
    fa = afp.fingerprint(_wav(tmp_path / "a.wav", A))
    fc = afp.fingerprint(_wav(tmp_path / "c.wav", C))
    assert afp.similarity(fa, fc) < afp.AUDIO_WARN


def test_missing_or_bad_file_is_safe(tmp_path):
    assert afp.fingerprint(tmp_path / "nahi.wav") is None
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not a wav")
    assert afp.fingerprint(bad) is None
    assert afp.similarity(None, None) == 0.0