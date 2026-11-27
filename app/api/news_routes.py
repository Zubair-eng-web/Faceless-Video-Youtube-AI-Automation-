"""Task 107c: News / Talk Show API: script, start (sirf approved), progress, resume."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.core.config import settings
from app.services import long_pipeline as lp
from app.services import news_core as nc
from app.services import news_gen
from app.services import news_pipeline as npl


class SourceIn(BaseModel):
    title: str
    url: str = ""
    text: str = ""


class ScriptReq(BaseModel):
    topic: str
    format: str = "news"
    mode: str = "fictional"
    language: str = "English"
    minutes: int = 3
    speakers: int = 2
    sources: list[SourceIn] = Field(default_factory=list)
    fictional_ack: bool = False


class StartReq(BaseModel):
    script: dict
    channel_id: int | None = None
    approved: bool = False


def register_news_routes(app: FastAPI, path, runner=None, lock=None, output_dir=None, client_factory=None):
    runner = runner or npl.default_news_runner
    if lock is None:
        from app.services.production import JOB_LOCK as lock
    out_root = Path(output_dir) if output_dir else Path(settings.output_dir)

    def make_client():
        if client_factory:
            return client_factory()
        from app.services.long_script import make_client as mk
        return mk()

    def run_job(video_id, run_dir):
        with lock:
            try:
                db.transition(path, video_id, "generating", {"queued"})
                result = runner(run_dir=str(run_dir))
                db.finish_video(path, video_id, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, video_id, str(exc) or type(exc).__name__)

    def news_video(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        if not v["run_dir"] or not (Path(v["run_dir"]) / npl.SCRIPT_FILE).is_file():
            raise HTTPException(404, "This is not a news/talk show video")
        return v

    @app.post("/news/script")
    def news_script(body: ScriptReq):
        if body.mode == "fictional" and not body.fictional_ack:
            raise HTTPException(422, "Fictional mode needs confirmation that everything is fictional")
        try:
            script = news_gen.generate_script(make_client(), body.topic, body.format, body.mode, body.language,
                                              body.minutes, body.speakers, [s.model_dump() for s in body.sources])
        except nc.NewsScriptError as exc:
            raise HTTPException(422, str(exc))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, "AI could not respond: " + str(exc))
        return {"script": nc.to_dict(script), "seconds": round(nc.total_seconds(script), 1),
                "errors": nc.validate(script)}

    @app.post("/news/start", status_code=202)
    def news_start(body: StartReq, background: BackgroundTasks):
        if not body.approved:
            raise HTTPException(409, "Script is not approved yet. Review and approve it first.")
        try:
            script = nc.from_dict(body.script)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, "Invalid script format: " + str(exc))
        nc.assign_voices(script)
        errs = nc.validate(script)
        if errs:
            raise HTTPException(422, "; ".join(errs))
        channel = db.get_channel(path, body.channel_id) if body.channel_id is not None else None
        if body.channel_id is not None and channel is None:
            raise HTTPException(404, "Channel not found")
        vid = db.create_job(path, body.channel_id, script.title, script.language)
        slug = re.sub(r"[^a-z0-9]+", "_", script.title.lower()).strip("_")[:30] or "news"
        run = out_root / "runs" / ("%s_news_%s" % (time.strftime("%Y%m%d_%H%M%S"), slug))
        run.mkdir(parents=True, exist_ok=True)
        nc.save(script, run / npl.SCRIPT_FILE)
        (run / npl.PARAMS_FILE).write_text(json.dumps({"mode": script.mode, "format": script.format}), encoding="utf-8")
        lp.write_progress(run, status="queued", stage="queued", pct=0)
        db.set_run_dir(path, vid, str(run))
        background.add_task(run_job, vid, str(run))
        return {"id": vid, "status": "queued"}

    @app.get("/videos/{video_id}/news")
    def news_detail(video_id: int):
        v = news_video(video_id)
        run = Path(v["run_dir"])
        rep = run / "voice_report.json"
        return {"id": video_id, "status": v["status"], "error": v["error"],
                "progress": lp.read_progress(run), "script": nc.to_dict(nc.load(run / npl.SCRIPT_FILE)),
                "voice": json.loads(rep.read_text(encoding="utf-8")) if rep.is_file() else None}

    @app.post("/videos/{video_id}/news/resume", status_code=202)
    def news_resume(video_id: int, background: BackgroundTasks):
        v = news_video(video_id)
        try:
            db.transition(path, video_id, "queued", {"failed", "needs_review"})
        except db.InvalidTransitionError as exc:
            raise HTTPException(409, str(exc))
        lp.write_progress(v["run_dir"], status="queued", error=None)
        background.add_task(run_job, video_id, v["run_dir"])
        return {"id": video_id, "status": "queued"}