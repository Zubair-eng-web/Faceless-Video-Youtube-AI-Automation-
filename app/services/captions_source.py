"""Run folder se SRT: Short (voiceover.json) aur Long (narration/scene_XXX.json) dono."""
import json
import subprocess
from pathlib import Path

from app.services.captions_srt import CaptionError, cues_from_words, write_srt
from app.services.tts import Voiceover


def probe_audio(path, runner=subprocess.run):
    """mp3 ki asli lambai (seconds); na mile to None."""
    try:
        r = runner(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                    "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
        return float(r.stdout.strip())
    except (OSError, ValueError):
        return None


def _flatten(scenes_with_offsets):
    out = []
    for words, offset in scenes_with_offsets:
        for w in words:
            out.append((w.text, offset + w.start, offset + w.end))
    out.sort(key=lambda x: x[1])
    return out


def words_from_run(run_dir, probe=probe_audio):
    """[(text, start, end)] poori video ke hisaab se. Pehle voiceover.json, warna narration/scene_*.json."""
    run = Path(run_dir)
    vo_file = run / "voiceover.json"
    if vo_file.is_file():
        try:
            vo = Voiceover.model_validate_json(vo_file.read_text(encoding="utf-8"))
            words = _flatten([(s.words, s.start_offset) for s in vo.scenes])
            if words:
                return words
        except ValueError:
            pass
    files = sorted((run / "narration").glob("scene_*.json"))
    if not files:
        raise CaptionError("Na voiceover.json mili na narration/scene_*.json")
    from app.services.tts import SceneAudio
    pairs, offset = [], 0.0
    for f in files:
        try:
            audio = SceneAudio.model_validate(json.loads(f.read_text(encoding="utf-8"))["audio"])
        except (ValueError, KeyError, TypeError) as exc:
            raise CaptionError(f"{f.name} parh nahi saka: {exc}") from exc
        pairs.append((audio.words, offset))
        real = probe(audio.path) if Path(audio.path).is_file() else None
        offset += real if real else audio.duration
    return _flatten(pairs)


def build_run_srt(run_dir, out_path=None, probe=probe_audio) -> Path:
    cues = cues_from_words(words_from_run(run_dir, probe=probe))
    return write_srt(cues, out_path or Path(run_dir) / "captions.srt")
