"""Edge TTS voiceover: har scene ki audio, asli duration aur word-level timestamps."""
import asyncio
import shutil
import json
import hashlib
import re
import subprocess
import time
from pathlib import Path

import edge_tts
from pydantic import BaseModel

from app.core.models import Storyboard

TICKS_PER_SECOND = 10_000_000  # Edge TTS offsets 100 nanosecond ticks me deta hai
DEFAULT_VOICE = "en-US-AndrewNeural"

VOICES = {
    "English": "en-US-AndrewNeural",
    "Hindi": "hi-IN-MadhurNeural",
    "Urdu": "ur-PK-AsadNeural",
    "Spanish": "es-ES-AlvaroNeural",
    "French": "fr-FR-HenriNeural",
    "Arabic": "ar-SA-HamedNeural",
}


class TTSError(RuntimeError):
    pass


class WordTiming(BaseModel):
    text: str
    start: float
    end: float


class SceneAudio(BaseModel):
    number: int
    path: str
    start_offset: float
    duration: float
    words: list[WordTiming]  # scene ke andar ka waqt (scene ke start se)


class Voiceover(BaseModel):
    path: str
    voice: str
    duration: float
    scenes: list[SceneAudio]

    @property
    def words(self) -> list[WordTiming]:
        """Poori video ke hisab se word timings."""
        result: list[WordTiming] = []
        for scene in self.scenes:
            result.extend(shift_words(scene.words, scene.start_offset))
        return result


def ticks_to_seconds(ticks: int) -> float:
    return round(ticks / TICKS_PER_SECOND, 3)


def shift_words(words: list[WordTiming], offset: float) -> list[WordTiming]:
    return [WordTiming(text=w.text, start=round(w.start + offset, 3), end=round(w.end + offset, 3)) for w in words]


def fallback_word_timings(text: str, duration: float) -> list[WordTiming]:
    """Agar Edge TTS ne word events na diye, to lafzon ki lambai ke hisab se andaza."""
    words = text.split()
    if not words or duration <= 0:
        return []
    weights = [len(w) + 1 for w in words]
    total = sum(weights)
    result, done = [], 0
    for word, weight in zip(words, weights):
        start = duration * done / total
        done += weight
        end = duration * done / total
        result.append(WordTiming(text=word, start=round(start, 3), end=round(end, 3)))
    return result


def pick_voice(language: str, voice: str | None = None) -> str:
    if voice:
        return voice
    name = language.strip().title()
    if name not in VOICES:
        raise ValueError(f"'{language}' ki voice set nahi. Maujood: {', '.join(VOICES)}")
    return VOICES[name]


async def edge_synthesize(text: str, voice: str, rate: str, path: Path) -> list[WordTiming]:
    """Audio file likhta hai aur word timings wapas deta hai."""
    try:
        communicate = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:  # purani edge-tts me boundary option nahi hota
        communicate = edge_tts.Communicate(text, voice, rate=rate)
    words: list[WordTiming] = []
    with open(path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = ticks_to_seconds(chunk["offset"])
                end = round(start + ticks_to_seconds(chunk["duration"]), 3)
                words.append(WordTiming(text=chunk["text"], start=start, end=end))
    return words


def audio_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise TTSError(f"ffprobe fail: {result.stderr.strip()[-300:]}")
    return float(result.stdout.strip())


def concat_audio(paths: list[Path], out_path: Path) -> None:
    list_file = Path(out_path).with_suffix(".txt")
    lines = []
    for p in paths:
        safe = str(Path(p).resolve()).replace("\\", "/").replace("'", "'\\''")
        lines.append(f"file '{safe}'")
    list_file.write_text("\n".join(lines), encoding="utf-8")
    result = subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(list_file), "-c:a", "libmp3lame", "-q:a", "2", str(out_path)],
        capture_output=True, text=True,
    )
    list_file.unlink(missing_ok=True)
    if result.returncode != 0:
        raise TTSError(f"ffmpeg audio jorne me fail: {result.stderr.strip()[-300:]}")


LEAD_PAD = 0.10   # pehle lafz se pehle itni khamoshi rakhni hai
TAIL_PAD = 0.40   # aakhri lafz ke baad itni khamoshi rakhni hai
MIN_TRIM = 0.25   # is se kam khamoshi kaatna faida nahi


def silence_trim(words: list[WordTiming], duration: float):
    """(start, length) jo awaaz ke shuru aur aakhir ki zyada khamoshi kaat de. Zarurat na ho to None."""
    start = max(0.0, words[0].start - LEAD_PAD)
    end = min(duration, words[-1].end + TAIL_PAD)
    if start + (duration - end) < MIN_TRIM:
        return None
    return round(start, 3), round(end - start, 3)


def trim_audio(path, start: float, length: float) -> None:
    path = Path(path)
    tmp = path.with_suffix(".trim.mp3")
    result = subprocess.run(
        ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(path),
         "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-c:a", "libmp3lame", "-q:a", "2", str(tmp)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise TTSError(f"ffmpeg audio kaatne me fail: {result.stderr.strip()[-300:]}")
    tmp.replace(path)


FALLBACK_VOICES = {
    "ur-PK-AsadNeural": "ur-PK-UzmaNeural",
    "ur-PK-UzmaNeural": "ur-PK-AsadNeural",
    "en-US-AndrewNeural": "en-US-GuyNeural",
    "hi-IN-MadhurNeural": "hi-IN-SwaraNeural",
    "es-ES-AlvaroNeural": "es-ES-ElviraNeural",
    "fr-FR-HenriNeural": "fr-FR-DeniseNeural",
    "ar-SA-HamedNeural": "ar-SA-ZariyahNeural",
}

_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")


def clean_tts_text(text: str) -> str:
    """TTS ke liye text saaf: emoji, markdown aur ajeeb nishan hata kar."""
    t = _EMOJI_RE.sub(" ", text or "")
    t = t.replace("\u2026", ".").replace("\u2014", ", ").replace("\u2013", ", ")
    t = re.sub(r"[*_#`~^|<>\[\]{}\\]", " ", t)
    t = re.sub(r"\.{2,}", ".", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _scene_key(text: str, voice: str, rate: str) -> str:
    return hashlib.sha1(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()


def _cache_paths(path):
    p = Path(path)
    return p.with_name(p.name + ".rawcache"), p.with_name(p.name + ".wordscache.json")


def _load_cached_scene(path, key):
    """Pehle se bani hui scene ki audio aur word timings (bina trim wali) wapas deta hai."""
    raw, meta = _cache_paths(path)
    try:
        if not (raw.exists() and meta.exists()):
            return None
        data = json.loads(meta.read_text(encoding="utf-8"))
        if data.get("key") != key:
            return None
        shutil.copyfile(raw, path)
        return [WordTiming(**w) for w in data["words"]]
    except Exception:
        return None


def _save_cached_scene(path, key, words) -> None:
    raw, meta = _cache_paths(path)
    try:
        if not Path(path).exists():
            return
        shutil.copyfile(path, raw)
        meta.write_text(
            json.dumps({"key": key, "words": [w.model_dump() for w in words]}),
            encoding="utf-8",
        )
    except Exception:
        pass


def _synth_with_retry(synth, text, voice, rate, path, max_attempts, sleep) -> list[WordTiming]:
    """Aarzi NoAudioReceived ke liye: cache, saaf text, barhta intezar, aur aakhri koshish par doosri voice."""
    clean = clean_tts_text(text)
    if not re.search(r"\w", clean):
        raise TTSError(f"Scene ka text bolne layak nahi: {text!r}")
    key = _scene_key(clean, voice, rate)
    cached = _load_cached_scene(path, key)
    if cached is not None:
        return cached
    last_error = None
    for attempt in range(1, max_attempts + 1):
        use_voice = voice
        if attempt == max_attempts and max_attempts >= 4 and voice in FALLBACK_VOICES:
            use_voice = FALLBACK_VOICES[voice]
        try:
            words = asyncio.run(synth(clean, use_voice, rate, path))
        except Exception as exc:
            last_error = exc
            if attempt < max_attempts:
                sleep(2.0 * attempt)
            continue
        if use_voice == voice:
            _save_cached_scene(path, key, words)
        return words
    raise TTSError(f"Voiceover {max_attempts} koshish ke baad bhi fail: {last_error}") from last_error


def generate_voiceover(
    board: Storyboard,
    out_dir,
    voice: str | None = None,
    rate: str = "+0%",
    synth=edge_synthesize,
    duration_fn=audio_duration,
    concat_fn=concat_audio,
    trim_fn=trim_audio,
    max_attempts: int = 6,
    sleep=time.sleep,
) -> Voiceover:
    voice_name = pick_voice(board.language, voice)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    scenes: list[SceneAudio] = []
    offset = 0.0
    for scene in board.scenes:
        path = out_dir / f"scene_{scene.number:02d}.mp3"
        words = _synth_with_retry(synth, scene.narration, voice_name, rate, path, max_attempts, sleep)
        duration = round(duration_fn(path), 3)
        if words:
            trim = silence_trim(words, duration)
            if trim:
                trim_fn(path, trim[0], trim[1])
                words = shift_words(words, -trim[0])
                duration = round(duration_fn(path), 3)
        else:
            words = fallback_word_timings(scene.narration, duration)
        scenes.append(SceneAudio(number=scene.number, path=str(path), start_offset=round(offset, 3),
                                 duration=duration, words=words))
        offset += duration

    full_path = out_dir / "voiceover.mp3"
    concat_fn([Path(s.path) for s in scenes], full_path)
    return Voiceover(path=str(full_path), voice=voice_name, duration=round(offset, 3), scenes=scenes)


def apply_durations(board: Storyboard, voiceover: Voiceover) -> Storyboard:
    """Andaze wali durations ki jagah voiceover ki asli durations lagana."""
    actual = {s.number: s.duration for s in voiceover.scenes}
    scenes = [sc.model_copy(update={"duration": actual.get(sc.number, sc.duration)}) for sc in board.scenes]
    return board.model_copy(update={"scenes": scenes})
