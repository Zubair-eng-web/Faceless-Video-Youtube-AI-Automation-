"""Documentary Studio API (Task 108): templates, generate, detail, resume."""
import json
import re
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.core.config import settings
from app.services import documentary as dc
from app.services import long_pipeline as lp
from app.services.tts import pick_voice


class DocumentaryRequest(BaseModel):
    topic: str = Field(min_length=3)
    template: str = "science"
    channel_id: int | None = None
    language: str | None = None
    minutes: float = Field(10.0, ge=3, le=20)
    voice: str | None = None


def _read(run, name):
    f = Path(run) / name
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None


def register_documentary_routes(app: FastAPI, path, runner=None, lock=None, output_dir=None):
    runner = runner or lp.default_long_runner
    if lock is None:
        from app.services.production import JOB_LOCK as lock
    out_root = Path(output_dir) if output_dir else Path(settings.output_dir)

    def run_job(video_id, run_dir):
        with lock:
            try:
                db.transition(path, video_id, "generating", {"queued"})
                p = _read(run_dir, "long_params.json") or {}
                style = dc.style_for(p.get("documentary"))
                result = runner(topic=p["topic"], language=p["language"], minutes=p["minutes"],
                                voice=p.get("voice"), run_dir=str(run_dir), style=style, transition=0.4)
                db.finish_video(path, video_id, result)
                try:
                    dc.save_sources(run_dir)
                except Exception as exc:  # noqa: BLE001
                    print(f"Sources report nahi bani: {exc}", flush=True)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, video_id, str(exc) or type(exc).__name__)

    def doc_video(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        p = _read(v["run_dir"], "long_params.json") if v["run_dir"] else None
        if not p or not p.get("documentary"):
            raise HTTPException(404, "This is not a documentary video")
        return v

    @app.get("/documentary/templates")
    def documentary_templates():
        return dc.list_templates()

    @app.post("/documentary/generate", status_code=202)
    def documentary_generate(body: DocumentaryRequest, background: BackgroundTasks):
        try:
            template = dc.normalize_template(body.template)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        channel = db.get_channel(path, body.channel_id) if body.channel_id is not None else None
        if body.channel_id is not None and channel is None:
            raise HTTPException(404, "Channel not found")
        language = body.language or (channel["language"] if channel else "English")
        voice = body.voice or (channel["voice"] if channel else None)
        try:
            pick_voice(language, voice)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        topic = " ".join(body.topic.split())
        vid = db.create_job(path, body.channel_id, topic, language)
        slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:30] or "doc"
        run = out_root / "runs" / f"{time.strftime('%Y%m%d_%H%M%S')}_doc_{slug}"
        run.mkdir(parents=True, exist_ok=True)
        (run / "long_params.json").write_text(json.dumps(
            {"topic": topic, "language": language, "minutes": body.minutes, "voice": voice,
             "series_id": None, "episode": None, "documentary": template}, ensure_ascii=False), encoding="utf-8")
        lp.write_progress(run, status="queued", stage="queued", pct=0)
        db.set_run_dir(path, vid, str(run))
        background.add_task(run_job, vid, str(run))
        return {"id": vid, "status": "queued", "template": template}

    @app.get("/videos/{video_id}/documentary")
    def documentary_detail(video_id: int):
        v = doc_video(video_id)
        r = v["run_dir"]
        p = _read(r, "long_params.json") or {}
        sources = _read(r, dc.SOURCES_FILE) or dc.build_sources(r)
        return {"id": video_id, "status": v["status"], "error": v["error"], "template": p.get("documentary"),
                "progress": lp.read_progress(r), "sources": sources}

    @app.post("/videos/{video_id}/documentary/resume", status_code=202)
    def documentary_resume(video_id: int, background: BackgroundTasks):
        v = doc_video(video_id)
        try:
            db.transition(path, video_id, "queued", {"failed", "needs_review"})
        except db.InvalidTransitionError as exc:
            raise HTTPException(409, str(exc))
        lp.write_progress(v["run_dir"], status="queued", error=None)
        background.add_task(run_job, video_id, v["run_dir"])
        return {"id": video_id, "status": "queued"}