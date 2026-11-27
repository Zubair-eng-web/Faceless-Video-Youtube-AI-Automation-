import shutil
from pathlib import Path

import pytest

from app.services import shayari_core as core
from app.services import shayari_ledger as led
from app.services import shayari_text as st
from app.services import shayari_voice as voice
from app.services import tts
from app.services.tts import WordTiming

OWN = {"type": "original", "confirmed_original": True, "poet": "Me"}
SINDHI = "\u06aa\u064a\u0626\u0646 \u067f\u0648 \u0686\u0648\u0627\u0646"
TEXT = "the moon is a lonely place\nit hides my tears\n\nI will rise again\nwith courage"
ANALYSIS = {"overall_emotion": "sad", "intensity": 6,
            "units": [{"index": 1, "emotion": "sad", "intensity": 8},
                      {"index": 2, "emotion": "motivational", "intensity": 5}]}


class Fakes:
    def __init__(self):
        self.calls, self.sil, self.joined = [], {}, {}

    def factory(self, pitch):
        async def synth(text, voice_name, rate, path):
            Path(path).write_bytes(b"x")
            self.calls.append({"text": text, "voice": voice_name, "rate": rate, "pitch": pitch})
            return [WordTiming(text="w", start=0.0, end=0.5)]
        return synth

    def silence(self, seconds, path):
        Path(path).write_bytes(b"s")
        self.sil[Path(path).name] = seconds

    def concat(self, paths, out):
        Path(out).write_bytes(b"c")
        self.joined[Path(out).name] = sum(self.duration(p) for p in paths)

    def duration(self, path):
        name = Path(path).name
        if name.startswith("unit_"):
            return 2.0
        if name.startswith("pause_"):
            return self.sil[name]
        return self.joined[name]


def build(tmp_path, poem=None, **kw):
    f = Fakes()
    poem = poem or st.build_poem(TEXT, rights=OWN)
    vo = voice.build_voiceover(poem, ANALYSIS, tmp_path / "v", synth_factory=f.factory, duration_fn=f.duration,
                               concat_fn=f.concat, silence_fn=f.silence, sleep=lambda s: None, **kw)
    return vo, f


def test_delivery_profile_differs_and_clamps():
    sad = voice.delivery_profile("sad", 8)
    joy = voice.delivery_profile("joyful", 8)
    assert sad["rate_pct"] < joy["rate_pct"] and sad["pause"] > joy["pause"]
    assert voice.delivery_profile("unknown")["rate_pct"] == voice.PROFILES["neutral"][0]
    assert voice.delivery_profile("sad", 10)["rate_pct"] < voice.delivery_profile("sad", 1)["rate_pct"]
    big = voice.delivery_profile("sad", 5, {"rate_pct": -99, "pitch_hz": 99, "pause": 99})
    assert big["rate_pct"] == voice.RATE_MIN and big["pitch_hz"] == voice.PITCH_MAX and big["pause"] == voice.PAUSE_MAX
    assert big["rate"] == "-35%" and big["pitch"] == "+12Hz"


def test_tts_text():
    assert voice.tts_text(["a b", "c d"], "English") == "a b, c d"
    assert voice.tts_text(["a b.", "c d"], "English") == "a b. c d"
    assert voice.tts_text(["x", "y"], "Urdu") == "x\u060c y"


def test_choose_voice():
    assert voice.choose_voice("English") == tts.VOICES["English"]
    assert voice.choose_voice("Urdu", gender="female") == "ur-PK-UzmaNeural"
    assert voice.choose_voice("Sindhi", voice="custom-voice") == "custom-voice"
    with pytest.raises(core.ShayariError):
        voice.choose_voice("Sindhi")


def test_build_voiceover_scenes_and_profiles(tmp_path):
    vo, f = build(tmp_path)
    assert len(vo.scenes) == 2 and vo.voice == tts.VOICES["English"]
    assert vo.scenes[0].start_offset == 0.0 and vo.scenes[1].start_offset == vo.scenes[0].duration
    assert vo.scenes[0].duration > 2.0
    assert vo.duration == round(sum(s.duration for s in vo.scenes), 3)
    assert f.calls[0]["rate"].startswith("-") and f.calls[0]["pitch"].endswith("Hz")
    assert f.calls[0]["rate"] != f.calls[1]["rate"]
    assert "place," in f.calls[0]["text"]
    assert (tmp_path / "v" / "voiceover.json").is_file()
    assert core.read_json(tmp_path / "v" / "shayari_voice.json")["mode"] == "tts"


def test_last_unit_gets_tail_pause(tmp_path):
    vo, f = build(tmp_path)
    assert vo.scenes[1].duration == round(2.0 + voice.TAIL_PAUSE, 3)


def test_female_voice(tmp_path):
    vo, f = build(tmp_path, gender="female")
    assert vo.voice == "en-US-AriaNeural" and f.calls[0]["voice"] == "en-US-AriaNeural"


def test_sindhi_blocked_without_recording(tmp_path):
    f = Fakes()
    poem = st.build_poem(SINDHI, rights=OWN)
    with pytest.raises(core.ShayariError):
        voice.build_voiceover(poem, ANALYSIS, tmp_path / "v", synth_factory=f.factory, duration_fn=f.duration,
                              concat_fn=f.concat, silence_fn=f.silence)
    assert f.calls == []


def test_rights_missing_blocks(tmp_path):
    f = Fakes()
    poem = st.build_poem(TEXT)
    with pytest.raises(core.ShayariError):
        voice.build_voiceover(poem, ANALYSIS, tmp_path / "v", synth_factory=f.factory, duration_fn=f.duration,
                              concat_fn=f.concat, silence_fn=f.silence)
    assert f.calls == []


def test_ledger_flags_edge_tts_as_unverified(tmp_path):
    db = tmp_path / "t.db"
    build(tmp_path, db_path=db, video_id=4)
    items = led.list_assets(db, video_id=4)
    assert items[0]["asset_type"] == "voice" and "UNVERIFIED" in items[0]["license"]
    assert [a["name"] for a in led.unlicensed_assets(db, video_id=4)] == ["voiceover.mp3"]


def fake_convert(src, dst):
    Path(dst).write_bytes(b"m")


def test_ingest_requires_owner_confirmation(tmp_path):
    poem = st.build_poem(SINDHI, rights=OWN)
    rec = tmp_path / "rec.wav"
    rec.write_bytes(b"x")
    with pytest.raises(core.ShayariError):
        voice.ingest_recording(poem, rec, tmp_path / "o", owner_confirmed=False,
                               duration_fn=lambda p: 10.0, convert_fn=fake_convert)


def test_ingest_recording_ok(tmp_path):
    db = tmp_path / "t.db"
    poem = st.build_poem(TEXT, rights=OWN)
    rec = tmp_path / "rec.wav"
    rec.write_bytes(b"x")
    vo = voice.ingest_recording(poem, rec, tmp_path / "o", owner_confirmed=True, speaker="Me", db_path=db,
                                video_id=7, duration_fn=lambda p: 10.0, convert_fn=fake_convert)
    assert vo.voice == "user-recording" and vo.duration == 10.0
    assert abs(sum(s.duration for s in vo.scenes) - 10.0) < 0.01
    assert vo.scenes[1].start_offset == vo.scenes[0].duration
    assert core.read_json(tmp_path / "o" / "shayari_voice.json")["timing"] == "estimated"
    assert led.unlicensed_assets(db, video_id=7) == []


def test_ingest_bad_inputs(tmp_path):
    poem = st.build_poem(TEXT, rights=OWN)
    with pytest.raises(core.ShayariError):
        voice.ingest_recording(poem, tmp_path / "nope.wav", tmp_path / "o", owner_confirmed=True)
    bad = tmp_path / "rec.txt"
    bad.write_bytes(b"x")
    with pytest.raises(core.ShayariError):
        voice.ingest_recording(poem, bad, tmp_path / "o", owner_confirmed=True)


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg nahi mila")
def test_make_silence_real_ffmpeg(tmp_path):
    out = voice.make_silence(0.5, tmp_path / "s.mp3")
    assert out.is_file() and 0.3 < tts.audio_duration(out) < 0.9
