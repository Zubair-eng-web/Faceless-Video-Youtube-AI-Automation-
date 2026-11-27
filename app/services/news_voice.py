"""Task 107b: har speaker ki alag Edge TTS awaaz, asli timeline.

tts.py ke _synth_with_retry (cache, retry, fallback voice) aur silence_trim reuse hote hain.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from app.services import news_core as nc


def generate_voice(script, run_dir, synth=None, duration_fn=None, concat_fn=None, trim_fn=None,
                   max_attempts=6, sleep=time.sleep, rate="+0%"):
    from app.services import tts
    synth = synth or tts.edge_synthesize
    duration_fn = duration_fn or tts.audio_duration
    concat_fn = concat_fn or tts.concat_audio
    trim_fn = trim_fn or tts.trim_audio
    nc.assert_valid(script)
    run_dir = Path(run_dir)
    lines_dir = run_dir / "voice_lines"
    lines_dir.mkdir(parents=True, exist_ok=True)
    voices = {s.id: s.voice for s in script.speakers}
    paths, timeline, t = [], [], 0.0
    for i, ln in enumerate(script.lines):
        voice = voices.get(ln.speaker) or tts.pick_voice(script.language)
        p = lines_dir / ("line_%03d.mp3" % (i + 1))
        words = tts._synth_with_retry(synth, ln.text, voice, rate, p, max_attempts, sleep)
        d = round(duration_fn(p), 3)
        if words:
            trim = tts.silence_trim(words, d)
            if trim:
                trim_fn(p, trim[0], trim[1])
                d = round(duration_fn(p), 3)
        paths.append(p)
        timeline.append({"index": i, "speaker": ln.speaker, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    full = run_dir / "voice.mp3"
    concat_fn(paths, full)
    out = {"path": str(full), "duration": round(t, 3), "timeline": timeline, "voices": voices}
    (run_dir / "voice_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out