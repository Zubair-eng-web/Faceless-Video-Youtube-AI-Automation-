"""Render Queue API: /queue/*. Handlers purane pipelines ko hi chalate hain (JOB_LOCK ke saath)."""
import json
import re
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.services import jobcontrol as jc
from app.services import render_queue as rq


class QueueJob(BaseModel):
    kind: str = Field(pattern="^(short|long|redo|multi)$")
    topic: str = Field(default="", max_length=300)
    channel_id: int | None = None
    language: str = "English"
    seconds: int = Field(default=40, ge=15, le=90)
    minutes: float = Field(default=10.0, ge=3.0, le=20.0)
    video_id: int | None = None
    state: dict | None = None


def _slug(text, n=30):
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")[:n] or "job"


def make_handler(path, output_dir=None, lock=None):
    from app.core.config import settings
    from app.services import long_pipeline as lp
    out_root = Path(output_dir) if output_dir else Path(settings.output_dir)

    def get_lock():
        if lock is not None:
            return lock
        from app.services.production import JOB_LOCK
        return JOB_LOCK

    def channel_of(job):
        return db.get_channel(path, job["channel_id"]) if job["channel_id"] else None

    def new_long_video(job, p, prefix, topic, extra):
        ch = channel_of(job)
        language = p.get("language") or (ch or {}).get("language") or "English"
        voice = (ch or {}).get("voice")
        vid = db.create_job(path, job["channel_id"], topic, language)
        run = out_root / "runs" / f"{time.strftime('%Y%m%d_%H%M%S')}_{prefix}{_slug(topic)}"
        run.mkdir(parents=True, exist_ok=True)
        params = {"topic": topic, "language": language, "minutes": p.get("minutes", 10), "voice": voice,
                  "series_id": None, "episode": None}
        params.update(extra)
        (run / "long_params.json").write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
        lp.write_progress(run, status="queued", stage="queued", pct=0)
        db.set_run_dir(path, vid, str(run))
        rq._set(path, job["id"], video_id=vid)
        return vid, str(run), params

    def reuse_video(job):
        """Retry par wahi video aur run folder (stages cache ki wajah se wahin se resume)."""
        v = db.get_video(path, job["video_id"]) if job.get("video_id") else None
        if not v or not v.get("run_dir"):
            return None
        try:
            db.transition(path, v["id"], "queued", {"failed", "needs_review", "ready"})
        except db.InvalidTransitionError:
            if db.get_video(path, v["id"])["status"] != "queued":
                raise
        return v

    def run_long(job, p, multi):
        v = reuse_video(job)
        if v:
            vid, run = v["id"], v["run_dir"]
            params = json.loads((Path(run) / "long_params.json").read_text(encoding="utf-8"))
        elif multi:
            from app.services import multitopic_state as ms
            state = p["state"]
            vid, run, params = new_long_video(job, p, "multi_", state["main_topic"], {"multi": True})
            ms.save_state(run, state)
        else:
            vid, run, params = new_long_video(job, p, "", job["topic"], {})
        with get_lock():
            try:
                db.transition(path, vid, "generating", {"queued"})
                if multi:
                    from app.services.multitopic_gen import default_multi_runner
                    result = default_multi_runner(run_dir=run, voice=params.get("voice"), transition=0.4)
                else:
                    result = lp.default_long_runner(topic=params["topic"], language=params["language"],
                                                    minutes=params["minutes"], voice=params.get("voice"),
                                                    run_dir=run, style=None, transition=0.4)
                db.finish_video(path, vid, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, vid, str(exc) or type(exc).__name__)
                raise
        return {"video_id": vid}

    def run_short(job, p):
        from app.api.runner import default_runner
        ch = channel_of(job)
        vid = db.create_job(path, job["channel_id"], job["topic"], p.get("language", "English"))
        rq._set(path, job["id"], video_id=vid)
        with get_lock():
            try:
                db.transition(path, vid, "generating", {"queued"})
                result = default_runner(topic=job["topic"] or None, niche=(ch or {}).get("niche", "") or "",
                                        language=p.get("language", "English"), seconds=p.get("seconds", 40),
                                        voice=(ch or {}).get("voice"),
                                        used_topics=db.used_topics(path, job["channel_id"]))
                db.finish_video(path, vid, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, vid, str(exc) or type(exc).__name__)
                raise
        return {"video_id": vid}

    def run_redo(job, p):
        from app.services.redo import default_redo
        vid = p.get("video_id")
        video = db.get_video(path, vid) if vid else None
        if not video:
            raise ValueError("redo ke liye video_id zaroori hai")
        with get_lock():
            try:
                db.transition(path, vid, "queued", {"ready", "needs_review", "failed"})
                db.transition(path, vid, "generating", {"queued"})
                result = default_redo(run_dir=video["run_dir"], edits=[], branding=None)
                db.finish_video(path, vid, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, vid, str(exc) or type(exc).__name__)
                raise
        return {"video_id": vid}

    def handler(job):
        p = json.loads(job["params"] or "{}")
        kind = job["kind"]
        if kind == "short":
            return run_short(job, p)
        if kind == "long":
            return run_long(job, p, multi=False)
        if kind == "multi":
            return run_long(job, p, multi=True)
        if kind == "redo":
            return run_redo(job, p)
        raise ValueError("Unknown kind")
    return handler


def register_queue_routes(app: FastAPI, path, start_worker: bool = True, handler=None) -> None:
    rq.init_queue(path)
    rq.mark_stale(path)
    if start_worker:
        rq.Worker(path, handler or make_handler(path)).start()

    @app.get("/queue")
    def queue_list(status: str | None = None, limit: int = 100):
        return {"summary": rq.summary(path), "jobs": rq.list_jobs(path, status, max(1, min(limit, 300))),
                "concurrency": rq.concurrency(), "max_retries": rq.max_retries(), "resources": jc.status()}

    @app.post("/queue", status_code=201)
    def queue_add(body: QueueJob):
        topic = body.topic.strip()
        if body.kind == "short" and not topic and body.channel_id is None:
            raise HTTPException(422, "A topic or channel is required")
        if body.kind == "long" and len(topic) < 3:
            raise HTTPException(422, "A long video needs a topic (at least 3 characters)")
        if body.kind == "redo" and not body.video_id:
            raise HTTPException(422, "video_id is required for redo")
        params = {"language": body.language, "seconds": body.seconds, "minutes": body.minutes,
                  "video_id": body.video_id}
        if body.kind == "multi":
            from app.services import multitopic_state as ms
            try:
                approved = bool(body.state) and ms.is_approved(body.state)
            except Exception:  # noqa: BLE001
                approved = False
            if not approved:
                raise HTTPException(409, "Multi-Topic outline is not approved")
            params["state"] = body.state
            params["minutes"] = body.state.get("minutes", body.minutes)
            topic = body.state["main_topic"]
        try:
            return rq.enqueue(path, body.kind, topic, body.channel_id, json.dumps(params, ensure_ascii=False))
        except rq.DuplicateJobError as exc:
            raise HTTPException(409, str(exc)) from exc

    def _act(fn, job_id):
        try:
            return fn(path, job_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/queue/{job_id}/pause")
    def queue_pause(job_id: int):
        return _act(rq.pause, job_id)

    @app.post("/queue/{job_id}/resume")
    def queue_resume(job_id: int):
        return _act(rq.resume, job_id)

    @app.post("/queue/{job_id}/cancel")
    def queue_cancel(job_id: int):
        return _act(rq.cancel, job_id)

    @app.post("/queue/{job_id}/retry")
    def queue_retry(job_id: int):
        return _act(rq.retry, job_id)

    @app.get("/queue/{job_id}/logs")
    def queue_logs(job_id: int):
        if rq.get_job(path, job_id) is None:
            raise HTTPException(404, "Job not found")
        return {"logs": rq.job_logs(path, job_id)}