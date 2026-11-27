import wave

import numpy as np
import pytest

from app.services import shayari_core as core
from app.services import shayari_ledger as led
from app.services import shayari_music as music
from app.services import shayari_text as st

OWN = {"type": "original", "confirmed_original": True, "poet": "Me"}
POEM = st.build_poem("the moon is a lonely place\nit hides my tears", rights=OWN)
ANALYSIS = {"overall_emotion": "sad", "intensity": 6, "units": []}
AVOID = {"major": {6}, "minor": {1}, "dorian": {5}, "lydian": {3}, "mixolydian": {2}, "phrygian": {4},
         "harmonic_minor": {1, 2, 6}}


def test_seed_is_stable_and_salted():
    assert music.derive_seed("a", "sad") == music.derive_seed("a", "sad")
    assert music.derive_seed("a", "sad", "x") != music.derive_seed("a", "sad", "y")


def test_profiles_and_progressions_are_consistent():
    for name, prof in music.PROFILES.items():
        assert name in __import__("app.services.shayari_emotion", fromlist=["x"]).EMOTIONS
        for mode in prof["scales"]:
            assert mode in music.SCALES and mode in music.MODE_PROGS
    for mode, progs in music.MODE_PROGS.items():
        for prog in progs:
            assert not (set(prog) & AVOID[mode]), (mode, prog)
    assert all(not (set((0, 3)) & AVOID[m]) for m in ("dorian", "mixolydian"))


def test_compose_deterministic_and_varied():
    a = music.compose("sad", 5, 12, 42)
    b = music.compose("sad", 5, 12, 42)
    assert a["notes"] == b["notes"] and a["bpm"] == b["bpm"]
    variants = {tuple(music.compose("sad", 5, 12, s)["notes"]) for s in (1, 2, 3, 4)}
    assert len(variants) >= 2


def test_compose_notes_valid():
    comp = music.compose("joyful", 7, 20, 5)
    assert {n.voice for n in comp["notes"]} == set(music.VOICES)
    for n in comp["notes"]:
        assert 24 <= n.pitch <= 108 and n.dur > 0 and n.start >= 0 and n.vel > 0


def test_emotion_changes_tempo_and_spiritual_is_drone():
    assert music.compose("sad", 5, 10, 1)["bpm"] < music.compose("joyful", 5, 10, 1)["bpm"]
    assert music.compose("spiritual", 5, 20, 3)["progression"] == [0, 0, 3, 0]
    assert music.compose("unknown-emotion", 5, 10, 1)["bpm"] > 0


def test_synthesize_shape_level_and_fades():
    comp = music.compose("sad", 5, 6.0, 7)
    audio = music.synthesize(comp, 6.0, 7)
    assert audio.shape == (int(6.0 * music.SR), 2) and audio.dtype == np.float32
    assert 0.65 < float(np.max(np.abs(audio))) <= 0.71
    assert float(np.sqrt(np.mean(audio ** 2))) > 0.02
    assert abs(float(audio[0, 0])) < 0.01 and abs(float(audio[-1, 0])) < 0.01


def test_synthesize_deterministic():
    comp = music.compose("romantic", 5, 5.0, 11)
    a = music.synthesize(comp, 5.0, 11)
    b = music.synthesize(comp, 5.0, 11)
    assert np.array_equal(a, b)


def test_write_wav_and_midi(tmp_path):
    comp = music.compose("sad", 5, 5.0, 3)
    audio = music.synthesize(comp, 5.0, 3)
    wav = music.write_wav(tmp_path / "a.wav", audio)
    with wave.open(str(wav), "rb") as w:
        assert w.getnchannels() == 2 and w.getframerate() == music.SR
        assert abs(w.getnframes() / music.SR - 5.0) < 0.01
    mid = music.write_midi(tmp_path / "a.mid", comp["notes"], comp["bpm"])
    data = mid.read_bytes()
    assert data[:4] == b"MThd" and data[14:18] == b"MTrk"
    assert int.from_bytes(data[18:22], "big") == len(data) - 22


def test_generate_music_end_to_end_and_ledger(tmp_path):
    db = tmp_path / "t.db"
    rep = music.generate_music(POEM, ANALYSIS, tmp_path / "m", seconds=6.0, salt="run1", db_path=db,
                               video_id=2, run_dir=tmp_path)
    assert rep["emotion"] == "sad" and rep["engine"] == music.ENGINE
    assert (tmp_path / "m" / "shayari_music.wav").is_file() and (tmp_path / "m" / "shayari_music.mid").is_file()
    assert core.read_json(tmp_path / "m" / "shayari_music.json")["seed"] == rep["seed"]
    items = led.list_assets(db, video_id=2)
    assert items[0]["asset_type"] == "music" and items[0]["seed"] == str(rep["seed"])
    assert led.unlicensed_assets(db, video_id=2) == []


def test_generate_music_salt_changes_seed(tmp_path):
    a = music.generate_music(POEM, ANALYSIS, tmp_path / "a", seconds=5.0, salt="one")
    b = music.generate_music(POEM, ANALYSIS, tmp_path / "b", seconds=5.0, salt="two")
    assert a["seed"] != b["seed"]


def test_generate_music_validation(tmp_path):
    with pytest.raises(ValueError):
        music.generate_music(POEM, ANALYSIS, tmp_path / "x", seconds=1)
    with pytest.raises(core.ShayariError):
        music.generate_music(st.build_poem("hello world poem"), ANALYSIS, tmp_path / "y", seconds=6)
