"""Sindhi Tarannum style engine (tajrubati): profile + har sher ka prosody plan + Gemini TTS.
Ye gaana nahi, mushaira-style recitation hai. Style sirf natural-language prompt se control hoti hai,
authenticity ki guarantee nahi; sunkar parkhna zaroori hai. Lafz ka waqt andaze se bantaa hai."""
import copy
import hashlib
import json
import re
import time
import wave
from pathlib import Path

from pydantic import BaseModel

from app.core.config import BASE_DIR, settings
from app.services import compliance, tts
from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_ledger as ledger
from app.services import shayari_pronounce as pron
from app.services import shayari_text as text_mod
from app.services import shayari_voice as voice_mod

PROFILE_FILE = Path(BASE_DIR) / "assets" / "sindhi_style.json"   # optional override
PRON_FILE = Path(BASE_DIR) / "assets" / "pronunciation_sd.json"
PLAN_FILE = "sindhi_prosody.json"
SR = 24000
PACES = ("slow", "medium")
PAUSE_MIN, PAUSE_MAX = 0.6, 2.5
TAIL_PAUSE = 0.5
DEFAULT_MODEL = "gemini-3.1-flash-tts-preview"
DEFAULT_VOICES = {"female": "Sulafat", "male": "Umbriel"}
TTS_NOTE = ("Gemini TTS Preview: lafz ka waqt andaze se hai, talaffuz aur andaaz sunkar check karein, "
            "monetization se pehle Google ke terms verify karein.")

DEFAULT_PROFILE = {
    "name": "Sindhi Tarannum",
    "base": ("Recite the following Sindhi poetry in the style of a poet at a mushaira (tarannum): slow, "
             "graceful, with natural rising and falling tonal movement and gentle stretching of key vowels. "
             "This is recitation, NOT singing: do not sing, do not add a tune or music, speak every word."),
    "accent": ("Use a natural Sindhi accent. Pronounce Sindhi-specific letters as Sindhi sounds (implosives such "
               "as \u067b \u068f \u0684 \u06b3 and the retroflex nasal \u06bb), never replace them with Urdu or "
               "Hindi equivalents. Do not read these instructions aloud and add no words."),
    "emotions": {
        "sad": {"voice": "soft, heavy-hearted, restrained", "pace": "slow", "pause": 1.6,
                "pitch": "starts low, small rise on the key word, falls slowly at the end of each line"},
        "heartbreak": {"voice": "pained and tender, voice almost breaking", "pace": "slow", "pause": 1.7,
                       "pitch": "low with a trembling rise on the emotional word, long fall at the end"},
        "romantic": {"voice": "gentle, warm and tender", "pace": "slow", "pause": 1.3,
                     "pitch": "soft rise through the line, light lift on the last word"},
        "motivational": {"voice": "confident and strong but still poetic", "pace": "medium", "pause": 0.9,
                         "pitch": "firm and rising through the line, strong landing at the end"},
        "spiritual": {"voice": "peaceful, graceful and reverent", "pace": "slow", "pause": 1.5,
                      "pitch": "level and calm, a long soft fall at the end of each line"},
        "nostalgic": {"voice": "wistful and warm", "pace": "slow", "pause": 1.4,
                      "pitch": "gentle waves, lingering on the last word"},
        "joyful": {"voice": "bright and light", "pace": "medium", "pause": 0.8,
                   "pitch": "lively rise, light playful fall"},
        "philosophical": {"voice": "thoughtful and measured", "pace": "slow", "pause": 1.2,
                          "pitch": "steady with a slight lift on the central idea"},
        "patriotic": {"voice": "proud and resonant", "pace": "medium", "pause": 1.0,
                      "pitch": "strong rise, firm fall"},
        "neutral": {"voice": "calm and natural", "pace": "slow", "pause": 1.2,
                    "pitch": "gentle rise and fall"},
    },
}
SYSTEM = ("You plan the delivery of Sindhi poetry recitation in tarannum (mushaira) style, not singing. "
          "Never change, translate or add poem words. Be specific and different for every couplet.")


class UnitProsody(BaseModel):
    index: int
    pace: str
    pitch_shape: str
    emphasis: list[str]
    pause_after: float
    delivery_note: str


class PlanDraft(BaseModel):
    units: list[UnitProsody]


def load_profile(path=None) -> dict:
    prof = copy.deepcopy(DEFAULT_PROFILE)
    try:
        data = json.loads(Path(path or PROFILE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return prof
    if isinstance(data, dict):
        for k in ("name", "base", "accent"):
            if isinstance(data.get(k), str) and data[k].strip():
                prof[k] = data[k]
        if isinstance(data.get("emotions"), dict):
            prof["emotions"].update({k: v for k, v in data["emotions"].items() if isinstance(v, dict)})
    return prof


def _emotion_row(profile, emotion) -> dict:
    return profile["emotions"].get(emotion) or profile["emotions"]["neutral"]


def _default_unit(idx, emotion, profile) -> dict:
    e = _emotion_row(profile, emotion)
    return {"index": idx, "pace": e["pace"], "pitch_shape": e["pitch"], "emphasis": [],
            "pause_after": float(e["pause"]), "delivery_note": e["voice"], "source": "profile"}


def build_plan_prompt(poem, analysis) -> str:
    blocks = []
    for u in poem["units"]:
        info = emo.unit_info(analysis, u["index"])
        blocks.append("[%d] emotion=%s intensity=%s meaning=%s\n%s" % (
            u["index"], info.get("emotion"), info.get("intensity"), info.get("meaning") or "-", u["text"]))
    return (
        "Plan the recitation of this Sindhi poem. Overall emotion: %s.\n"
        "For EACH numbered unit give: index, pace ('slow' or 'medium'), pitch_shape (one short English phrase "
        "describing how the voice should rise and fall across the lines, specific to this couplet), emphasis "
        "(0-3 words copied EXACTLY from that unit's text that deserve stress), pause_after (seconds, 0.6 to 2.5), "
        "delivery_note (short English phrase on voice quality). Vary the plan between couplets according to "
        "their meaning.\n\nPOEM:\n%s" % ((analysis or {}).get("overall_emotion", "neutral"), "\n\n".join(blocks)))


def finalize_plan(draft, poem, analysis, profile, source="gemini") -> dict:
    by_index = {}
    for u in (draft.units if draft else []):
        by_index.setdefault(int(u.index), u)
    rows = []
    for unit in poem["units"]:
        idx = int(unit["index"])
        emotion = emo.normalize_emotion(emo.unit_info(analysis, idx).get("emotion"))
        d = by_index.get(idx)
        row = _default_unit(idx, emotion, profile)
        if d is not None:
            row["pace"] = d.pace.strip().lower() if d.pace.strip().lower() in PACES else row["pace"]
            row["pitch_shape"] = " ".join(d.pitch_shape.split())[:160] or row["pitch_shape"]
            row["delivery_note"] = " ".join(d.delivery_note.split())[:120] or row["delivery_note"]
            row["emphasis"] = [w for w in dict.fromkeys(x.strip() for x in d.emphasis)
                               if w and w in unit["text"]][:3]
            row["pause_after"] = max(PAUSE_MIN, min(PAUSE_MAX, float(d.pause_after)))
            row["source"] = source
        row["emotion"] = emotion
        rows.append(row)
    return {"profile": profile["name"], "units": rows}


def make_plan(poem, analysis, client=None, run_dir=None, profile=None) -> dict:
    profile = profile or load_profile()
    try:
        if client is None:
            from app.services.gemini_client import make_gemini_client
            client = make_gemini_client()
        draft = client.generate_json(build_plan_prompt(poem, analysis), PlanDraft, system=SYSTEM, temperature=0.4)
        plan = finalize_plan(draft, poem, analysis, profile)
    except Exception as exc:  # noqa: BLE001
        plan = finalize_plan(None, poem, analysis, profile, source="profile")
        plan["warning"] = "Gemini prosody plan nahi bana (%s), profile ke defaults lage" % str(exc)[:100]
    if run_dir:
        core.write_json(Path(run_dir) / PLAN_FILE, plan)
    return plan


def spoken_text(unit, rules=None) -> str:
    """Asli sher ka text (sirf dictionary ki di hui spelling ke saath)."""
    rules = pron.load_rules(PRON_FILE) if rules is None else rules
    return pron.apply(voice_mod.tts_text(unit["lines"], "Sindhi"), "Sindhi", rules)


def build_tts_prompt(unit, row, profile, style="tarannum", rules=None) -> str:
    """COMPACT: ek chhoti line (lambi hidayat se model bhatak raha tha)."""
    pace = "slowly" if row.get("pace") == "slow" else "calmly"
    if style == "tarannum":
        head = ("Recite in Sindhi, %s and softly, like a poet at a mushaira (tarannum, NOT singing), "
                "with a natural Sindhi accent" % pace)
    else:
        head = "Read this Sindhi poetry clearly and naturally, with a Sindhi accent"
    return head + ":\n" + spoken_text(unit, rules)


def make_gemini_synth(model=None):
    """(prompt, voice) -> PCM bytes (16-bit, 24 kHz, mono)."""
    model = model or compliance.env_value("SINDHI_TTS_MODEL", DEFAULT_MODEL)

    def synth(prompt, voice):
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=settings.gemini_api_key)
        resp = client.models.generate_content(
            model=model, contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)))))
        cand = (resp.candidates or [None])[0]
        parts = getattr(getattr(cand, "content", None), "parts", None) or []
        audio = next((p.inline_data.data for p in parts if getattr(p, "inline_data", None)), None)
        if not audio:
            raise core.ShayariError("Gemini TTS ne audio nahi di (finish_reason: %s)" %
                                    getattr(cand, "finish_reason", None))
        return audio

    return synth


def trim_tail_glitch(a, sr=SR, scale=32768.0):
    """Aakhri 0.6s mein achanak bade uchhal (click ya shor) se pehle ka hissa rakhta hai."""
    import numpy as np
    look = int(0.6 * sr)
    if len(a) < 4:
        return a
    seg = np.asarray(a[-look:], dtype=np.float32) / scale
    idx = np.where(np.abs(np.diff(seg)) > 1.2)[0]
    if len(idx) == 0:
        return a
    cut = max(0, len(a) - len(seg) + int(idx[0]) - int(0.01 * sr))
    return a[:cut]


def write_pcm_wav(path, pcm) -> Path:
    import numpy as np
    raw = bytes(pcm)[: len(pcm) // 2 * 2]
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32)
    a = trim_tail_glitch(a)
    n = min(len(a), int(0.03 * SR))
    if n:
        a[-n:] *= np.linspace(1.0, 0.0, n, dtype=np.float32)
    a = np.concatenate([a, np.zeros(int(0.4 * SR), dtype=np.float32)])
    pcm = a.astype("<i2").tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm)
    return Path(path)


def pick_voice(gender, voice=None) -> str:
    if voice:
        return voice
    g = "male" if str(gender).lower() == "male" else "female"
    return compliance.env_value("SINDHI_TTS_VOICE_" + g.upper(), DEFAULT_VOICES[g])


def build_sindhi_voiceover(poem, analysis, out_dir, *, plan=None, gender="female", voice=None, style="tarannum",
                           client=None, synth_fn=None, duration_fn=None, concat_fn=None, silence_fn=None,
                           convert_fn=None, max_attempts=3, sleep=time.sleep, db_path=None, video_id=None,
                           run_dir=None, **_ignored) -> "tts.Voiceover":
    poem = text_mod.assert_ready(poem)
    profile = load_profile()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    plan = plan or make_plan(poem, analysis, client, run_dir=out.parent if run_dir else None, profile=profile)
    rows = {int(r["index"]): r for r in plan["units"]}
    voice_name = pick_voice(gender, None if (voice and "-" in voice) else voice)
    model = compliance.env_value("SINDHI_TTS_MODEL", DEFAULT_MODEL)
    synth_fn = synth_fn or make_gemini_synth(model)
    duration_fn = duration_fn or tts.audio_duration
    concat_fn = concat_fn or tts.concat_audio
    silence_fn = silence_fn or voice_mod.make_silence
    convert_fn = convert_fn or voice_mod.convert_to_mp3
    rules = pron.load_rules(PRON_FILE)

    scenes, report, offset, warns = [], [], 0.0, []
    units = poem["units"]
    for pos, unit in enumerate(units):
        idx = int(unit["index"])
        row = rows.get(idx) or _default_unit(idx, "neutral", profile)
        prompt = build_tts_prompt(unit, row, profile, style, rules)
        tag = hashlib.sha1(("%s|%s|%s" % (prompt, voice_name, model)).encode("utf-8")).hexdigest()[:8]
        speech = out / ("unit_%02d_%s.mp3" % (idx, tag))
        if not speech.exists():
            last = None
            for attempt in range(1, max_attempts + 1):
                try:
                    wav = write_pcm_wav(out / ("unit_%02d_%s.wav" % (idx, tag)), synth_fn(prompt, voice_name))
                    convert_fn(wav, speech)
                    last = None
                    break
                except Exception as exc:  # noqa: BLE001
                    last = exc
                    if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                        break
                    if attempt < max_attempts:
                        sleep(3 * attempt)
            if last is not None:
                hint = " (Gemini TTS ki quota khatam, kuch der ya kal dobara try karein, ya SINDHI_TTS_MODEL badlein)" if "429" in str(last) else ""
                raise core.ShayariError("Sindhi awaaz (sher %d) nahi bani: %s%s" % (idx, str(last)[:120], hint))
        speech_len = round(duration_fn(speech), 3)
        n_words = max(1, len(spoken_text(unit, rules).split()))
        spw = speech_len / n_words
        if spw > 3.5:
            for f in (speech, speech.with_suffix('.wav')):
                f.unlink(missing_ok=True)
            raise core.ShayariError("Sindhi awaaz (sher %d) bohat lambi bani: %.0fs, %d lafz (%.1fs per lafz). Model shayad hidayat bhi bol raha hai ya bhatak gaya. Baqi sheron par request nahi bheji." % (idx, speech_len, n_words, spw))
        if spw > 1.6 or spw < 0.2:
            msg = "sher %d ki awaaz sandeh wali hai (%.1fs, %.2fs per lafz): kata hua ya be-wajah lamba, sunkar check karein" % (idx, speech_len, spw)
            warns.append(msg)
            print("WARNING:", msg)
        words = tts.fallback_word_timings(spoken_text(unit, rules), speech_len)
        pause = TAIL_PAUSE if pos == len(units) - 1 else float(row["pause_after"])
        silence = out / ("pause_%02d_%d.mp3" % (idx, int(round(pause * 1000))))
        silence_fn(pause, silence)
        scene = out / ("scene_%02d.mp3" % idx)
        concat_fn([speech, silence], scene)
        dur = round(duration_fn(scene), 3)
        scenes.append(tts.SceneAudio(number=idx, path=str(scene), start_offset=round(offset, 3),
                                     duration=dur, words=words))
        offset += dur
        report.append({"index": idx, "pace": row["pace"], "pause": pause, "emphasis": row["emphasis"],
                       "pitch_shape": row["pitch_shape"], "speech_seconds": speech_len})
    full = out / "voiceover.mp3"
    concat_fn([Path(s.path) for s in scenes], full)
    vo = tts.Voiceover(path=str(full), voice="gemini:%s" % voice_name, duration=round(offset, 3), scenes=scenes)
    (out / "voiceover.json").write_text(vo.model_dump_json(), encoding="utf-8")
    core.write_json(out / "shayari_voice.json", {
        "mode": "gemini-tts", "model": model, "voice": voice_name, "language": "Sindhi", "style": style,
        "units": report, "total_seconds": vo.duration, "notes": [TTS_NOTE] + warns})
    if db_path:
        ledger.record_asset(db_path, "voice", "voiceover.mp3", "Google Gemini TTS (%s)" % model,
                            "UNVERIFIED: Gemini TTS preview terms, monetization se pehle verify karein",
                            video_id=video_id, run_dir=run_dir, model="%s/%s" % (model, voice_name),
                            prompt=poem.get("text", ""), params={"units": report}, path=full)
    return vo