import numpy as np

from app.services import shayari_sindhi as sd


def _voice(seconds=2.0):
    t = np.arange(int(sd.SR * seconds)) / sd.SR
    return (0.3 * 32768 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def test_glitch_at_end_is_trimmed():
    a = _voice()
    glitch = np.tile(np.array([32767, -32768], dtype=np.float32), 1800)  # ~150 ms
    out = sd.trim_tail_glitch(np.concatenate([a, glitch]))
    assert len(a) - 400 < len(out) <= len(a)


def test_clean_audio_is_untouched():
    a = _voice()
    assert len(sd.trim_tail_glitch(a)) == len(a)


def test_glitch_only_is_handled():
    out = sd.trim_tail_glitch(np.tile(np.array([32767, -32768], dtype=np.float32), 500))
    assert len(out) == 0