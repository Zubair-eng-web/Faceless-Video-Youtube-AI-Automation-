"""Task 107b: News pipeline: voice -> render -> quality -> package.

Progress long_pipeline ki progress file mein (stages ka runner reuse). Script pehle se
news_script.json mein hota hai (user review ke baad). Factual video hamesha needs_review.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace as NS

from pydantic import BaseModel, Field

from app.services import long_pipeline as lp
from app.services import news_core as nc
from app.services import news_render, news_voice

SCRIPT_FILE = "news_script.json"
PARAMS_FILE = "news_params.json"


class QualityLite(BaseModel):
    ok: bool
    stats: dict = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    issues: list[dict] = Field(default_factory=list)


def check_quality(script, video, voice_duration, probe):
    errors, warnings = [], []
    vp = Path(video)
    dur = 0.0
    if not vp.is_file() or vp.stat().st_size == 0:
        errors.append("video file nahi bani")
    else:
        try:
            dur = float(probe(vp))
        except Exception as exc:  # noqa: BLE001
            errors.append("ffprobe fail: " + str(exc))
    if dur and abs(dur - voice_duration) > 1.0:
        errors.append("video aur awaaz ki lambai mein farq: %.1fs vs %.1fs" % (dur, voice_duration))
    if voice_duration < 5:
        warnings.append("video bohat chhoti hai")
    if script.mode == "factual":
        warnings.append("factual video: publish se pehle sources aur claims khud verify karein")
    issues = [{"level": "error", "message": m} for m in errors] + [{"level": "warning", "message": m} for m in warnings]
    stats = {"duration": dur, "voice_duration": voice_duration, "lines": len(script.lines),
             "speakers": len(script.speakers)}
    return QualityLite(ok=not errors, stats=stats, errors=errors, warnings=warnings, issues=issues)


def build_package(script):
    from app.agents.seo_agent import SEOPack
    label = nc.label_text(script)
    if script.mode == "fictional":
        notice = "This is a FICTIONAL production. All people, organisations and events are invented."
    else:
        notice = "Factual summary based on the listed sources. Please verify before relying on it."
    parts = [notice, "Voices are AI-generated (synthetic).", ""]
    if script.sources:
        parts.append("Sources:")
        for s in script.sources:
            parts.append("- " + s.title + (" " + s.url if s.url else ""))
    desc = "\n".join(parts).strip()
    tags = ["news", "talk show", label.lower(), "ai generated"] + ([] if script.mode == "factual" else ["fiction"])
    hashtags = ["#" + label.title(), "#AIGenerated", "#Shorts"[:0] or "#NewsStudio"]
    return SEOPack(title=nc.clean_text(script.title)[:100], description=desc, hashtags=hashtags, tags=tags,
                   thumbnail_text=nc.clean_text(script.title)[:40])


def _d(c, *names):
    return {k: c.deps[k] for k in names if c.deps.get(k) is not None}


def st_voice(c):
    c.voice = news_voice.generate_voice(c.script, c.run, **_d(c, "synth", "duration_fn", "concat_fn",
                                                              "trim_fn", "sleep"))


def st_render(c):
    kw = _d(c, "run")
    c.video, c.thumb = news_render.render_news(c.script, c.voice, c.run, **kw)


def st_quality(c):
    probe = c.deps.get("probe")
    if probe is None:
        from app.services import tts
        probe = tts.audio_duration
    c.qa = check_quality(c.script, c.video, c.voice["duration"], probe)


def st_package(c):
    c.seo = build_package(c.script)


STAGES = [("voice", st_voice), ("render", st_render), ("quality", st_quality), ("package", st_package)]


def to_result(c):
    status = "ready" if c.qa.ok and c.script.mode != "factual" else "needs_review"
    return NS(topic=c.script.title, language=c.script.language, status=status, run_dir=str(c.run),
              video_path=str(c.video), thumbnail_path=str(c.thumb), title=c.seo.title,
              duration=float(c.qa.stats.get("duration") or 0.0), seo=c.seo, quality=c.qa)


def run_news_from_dir(run_dir, deps=None, log=print):
    run = Path(run_dir)
    script = nc.load(run / SCRIPT_FILE)
    nc.assert_valid(script)
    c = NS(run=run, script=script, deps=deps or {}, log=log)
    lp.run_stages(c, STAGES)
    return to_result(c)


def default_news_runner(run_dir, **_ignored):
    return run_news_from_dir(run_dir, log=lambda m: print(m, flush=True))