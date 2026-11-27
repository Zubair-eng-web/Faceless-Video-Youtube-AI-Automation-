"""Recitation engine (Task 88): emotion ke hisaab se awaaz, pauses aur word timings.

Purana tts.py reuse hota hai (retry, cache, word timings). Output tts.Voiceover hai, taake captions
aur video editor bina badle isse use kar saken. Kisi gulukar ya mashhoor awaaz ki nakal nahi.
"""
import hashlib
import subprocess
import time
from pathlib import Path

from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_ledger as ledger
from app.services import shayari_text as text_mod
from app.services import tts

AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
END_PUNCT = tuple(".,!?;:\u06d4\u061f\u060c\u061b\u0964")
FEMALE_VOICES = {"Urdu": "ur-PK-UzmaNeural", "English": "en-US-AriaNeural"}
# (rate %, pitch Hz, pause second har unit ke baad)
PROFILES = {
    "romantic": (-12, -2, 1.2), "heartbreak": (-18, -4, 1.6), "sad": (-20, -4, 1.6),
    "motivational": (0, 2, 0.8), "spiritual": (-15, -2, 1.5), "nostalgic": (-14, -2, 1.3),
    "joyful": (4, 3, 0.7), "philosophical": (-10, -1, 1.1), "patriotic": (-2, 1, 0.9),
    "neutral": (-8, 0, 1.0),
}
RATE_MIN, RATE_MAX = -35, 15
TARANNUM_PITCH = (0, 2, 1, 3)  # har sher ka halka sur-utaar
PITCH_MIN, PITCH_MAX = -12, 12
PAUSE_MIN, PAUSE_MAX = 0.3, 3.0
TAIL_PAUSE = 0.5
EDGE_NOTE = ("Edge TTS ek unofficial client hai. Monetization se pehle Microsoft ki terms ya official "
             "Azure Speech ka option verify karein.")


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def delivery_profile(emotion, intensity=5, overrides=None) -> dict:
    base_rate, base_pitch, base_pause = PROFILES.get(emotion, PROFILES["neutral"])
    try:
        level = int(intensity)
    except (TypeError, ValueError):
        level = 5
    level = _clamp(level, 1, 10)
    adj = round((level - 5) * 0.6)
    rate = base_rate + (adj if base_rate >= 0 else -adj)
    pitch = base_pitch
    pause = base_pause + (level - 5) * 0.05
    ov = overrides or {}
    if ov.get("rate_pct") is not None:
        rate = int(ov["rate_pct"])
    if ov.get("pitch_hz") is not None:
        pitch = int(ov["pitch_hz"])
    if ov.get("pause") is not None:
        pause = float(ov["pause"])
    rate = _clamp(rate, RATE_MIN, RATE_MAX)
    pitch = _clamp(pitch, PITCH_MIN, PITCH_MAX)
    pause = round(_clamp(pause, PAUSE_MIN, PAUSE_MAX), 2)
    return {"rate_pct": rate, "pitch_hz": pitch, "pause": pause,
            "rate": "%+d%%" % rate, "pitch": "%+dHz" % pitch}


def tts_text(lines, language) -> str:
    """Misron ke beech chhota break (comma) taake sher natural parha jaye."""
    comma = "," if language == "English" else "\u060c"
    clean = [ln.strip() for ln in lines if ln and ln.strip()]
    parts = []
    for i, ln in enumerate(clean):
        if i < len(clean) - 1 and not ln.endswith(END_PUNCT):
            ln = ln + comma
        parts.append(ln)
    return " ".join(parts)


def choose_voice(language, voice=None, gender="male") -> str:
    if voice:
        return voice
    if language not in core.VOICE_READY:
        raise core.ShayariError(
            "%s ki awaaz abhi khud nahi banti. Apni recording upload karein (ingest_recording) "
            "ya Roman Urdu ko Urdu script mein likhein." % language)
    if str(gender).lower() == "female" and language in FEMALE_VOICES:
        return FEMALE_VOICES[language]
    return tts.pick_voice(language)


def make_synth(pitch="+0Hz"):
    """tts._synth_with_retry ke liye synth function, pitch ke saath."""
    async def synth(text, voice, rate, path):
        import edge_tts
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
        except TypeError:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        words = []
        with open(path, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    start = tts.ticks_to_seconds(chunk["offset"])
                    end = round(start + tts.ticks_to_seconds(chunk["duration"]), 3)
                    words.append(tts.WordTiming(text=chunk["text"], start=start, end=end))
        return words
    return synth


def make_silence(seconds, path, runner=subprocess.run) -> Path:
    out = Path(path)
    result = runner(
        ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
         "-t", "%.3f" % seconds, "-c:a", "libmp3lame", "-q:a", "2", str(out)],
        capture_output=True, text=True)
    if result.returncode != 0:
        raise core.ShayariError("Khamoshi (pause) banane mein fail: " + (result.stderr or "").strip()[-300:])
    return out


def convert_to_mp3(src, dst, runner=subprocess.run) -> Path:
    out = Path(dst)
    result = runner(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(src), "-vn",
                     "-c:a", "libmp3lame", "-q:a", "2", str(out)], capture_output=True, text=True)
    if result.returncode != 0:
        raise core.ShayariError("Recording convert nahi hui: " + (result.stderr or "").strip()[-300:])
    return out


def _record(db_path, name, source, license_name, voice_name, poem, path, params, video_id, run_dir):
    if not db_path:
        return
    ledger.record_asset(db_path, "voice", name, source, license_name, video_id=video_id, run_dir=run_dir,
                        model=voice_name, prompt=poem.get("text", ""), params=params, path=path)


def build_voiceover(poem, analysis, out_dir, *, voice=None, gender="male", overrides=None, style="spoken", synth_factory=None,
                    duration_fn=None, concat_fn=None, silence_fn=None, max_attempts=3, sleep=time.sleep,
                    db_path=None, video_id=None, run_dir=None) -> "tts.Voiceover":
    """Har unit ek scene. max_attempts 3 rakha hai taake koshishon mein awaaz (voice) badal na jaye;
    kamyab units cache mein rehte hain, dobara chalane par sirf failed unit dobara banta hai."""
    poem = text_mod.assert_ready(poem)
    language = poem["language"]
    voice_name = choose_voice(language, voice, gender)
    synth_factory = synth_factory or make_synth
    duration_fn = duration_fn or tts.audio_duration
    concat_fn = concat_fn or tts.concat_audio
    silence_fn = silence_fn or make_silence
    overrides = overrides or {}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    units = poem["units"]
    scenes, report_units, offset = [], [], 0.0
    for pos, unit in enumerate(units):
        idx = int(unit["index"])
        info = emo.unit_info(analysis, idx)
        emotion = emo.normalize_emotion(info.get("emotion"))
        intensity = info.get("intensity", 5)
        ov = dict(overrides.get(idx) or overrides.get(str(idx)) or {})
        if style == "tarannum":
            base = delivery_profile(emotion, intensity)
            ov.setdefault("rate_pct", base["rate_pct"] - 5)
            ov.setdefault("pitch_hz", base["pitch_hz"] + TARANNUM_PITCH[pos % len(TARANNUM_PITCH)])
            ov.setdefault("pause", base["pause"] + 0.6)
        prof = delivery_profile(emotion, intensity, ov)
        from app.services import shayari_pronounce as pron
        spoken = pron.apply(tts_text(unit["lines"], language), language)
        tag = hashlib.sha1(("%s|%s|%s" % (prof["rate"], prof["pitch"], spoken)).encode("utf-8")).hexdigest()[:6]
        speech = out / ("unit_%02d_%s.mp3" % (idx, tag))
        words = tts._synth_with_retry(synth_factory(prof["pitch"]), spoken, voice_name, prof["rate"], speech,
                                      max_attempts, sleep)
        speech_len = round(duration_fn(speech), 3)
        if not words:
            words = tts.fallback_word_timings(spoken, speech_len)
        pause = TAIL_PAUSE if pos == len(units) - 1 else prof["pause"]
        silence = out / ("pause_%02d_%d.mp3" % (idx, int(round(pause * 1000))))
        silence_fn(pause, silence)
        scene = out / ("scene_%02d.mp3" % idx)
        concat_fn([speech, silence], scene)
        dur = round(duration_fn(scene), 3)
        scenes.append(tts.SceneAudio(number=idx, path=str(scene), start_offset=round(offset, 3),
                                     duration=dur, words=words))
        offset += dur
        report_units.append({"index": idx, "emotion": emotion, "intensity": intensity, "rate": prof["rate"],
                             "pitch": prof["pitch"], "pause": pause, "speech_seconds": speech_len})

    full = out / "voiceover.mp3"
    concat_fn([Path(s.path) for s in scenes], full)
    voiceover = tts.Voiceover(path=str(full), voice=voice_name, duration=round(offset, 3), scenes=scenes)
    (out / "voiceover.json").write_text(voiceover.model_dump_json(), encoding="utf-8")
    core.write_json(out / "shayari_voice.json", {
        "mode": "tts", "voice": voice_name, "language": language, "units": report_units,
        "total_seconds": voiceover.duration, "notes": [EDGE_NOTE]})
    _record(db_path, "voiceover.mp3", "Microsoft Edge TTS (edge-tts, unofficial client)",
            "UNVERIFIED: official licensed API nahi, monetization se pehle Microsoft terms check karein",
            voice_name, poem, full, {"units": report_units}, video_id, run_dir)
    return voiceover


def ingest_recording(poem, audio_path, out_dir, *, owner_confirmed=False, speaker="", db_path=None,
                     video_id=None, run_dir=None, duration_fn=None, convert_fn=None) -> "tts.Voiceover":
    """Apni (ya likhi ijazat wali) recording ko Voiceover banata hai. Timing andaze se hoti hai."""
    poem = text_mod.assert_ready(poem)
    if not owner_confirmed:
        raise core.ShayariError("Awaaz apni honi chahiye ya likhi ijazat maujood ho. "
                                "owner_confirmed=True se tasdeeq dein.")
    src = Path(audio_path)
    if src.suffix.lower() not in AUDIO_EXT:
        raise core.ShayariError("Audio format supported nahi. Maujood: " + ", ".join(sorted(AUDIO_EXT)))
    if not src.is_file():
        raise core.ShayariError("Recording file nahi mili: %s" % src)
    duration_fn = duration_fn or tts.audio_duration
    convert_fn = convert_fn or convert_to_mp3
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    full = out / "voiceover.mp3"
    convert_fn(src, full)
    total = round(duration_fn(full), 3)
    if total <= 0:
        raise core.ShayariError("Recording ki duration sahi nahi")
    units = poem["units"]
    weights = [u["word_count"] + 1.5 for u in units]
    wsum = sum(weights)
    scenes, offset = [], 0.0
    for i, (unit, w) in enumerate(zip(units, weights)):
        dur = round(total - offset, 3) if i == len(units) - 1 else round(total * w / wsum, 3)
        words = tts.fallback_word_timings(unit["text"].replace("\n", " "), dur)
        scenes.append(tts.SceneAudio(number=int(unit["index"]), path=str(full), start_offset=round(offset, 3),
                                     duration=dur, words=words))
        offset += dur
    voiceover = tts.Voiceover(path=str(full), voice="user-recording", duration=total, scenes=scenes)
    (out / "voiceover.json").write_text(voiceover.model_dump_json(), encoding="utf-8")
    core.write_json(out / "shayari_voice.json", {
        "mode": "recording", "speaker": speaker, "language": poem["language"], "timing": "estimated",
        "total_seconds": total,
        "notes": ["Timing andaze se hai (har unit ke alfaz ke hisaab se). Captions ki sync Task 91 mein behtar hogi.",
                  "Scene audio paths poori recording ki taraf ishara karte hain; Task 90 mein editor ke hisaab se adapt hoga."]})
    _record(db_path, "voiceover.mp3", "User recording (%s)" % (speaker or "unnamed"),
            "User-owned or written permission (owner confirmed by user)", "user-recording", poem, full,
            {"timing": "estimated"}, video_id, run_dir)
    return voiceover
