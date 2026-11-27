"""Multi-Topic API: suggest, plan, outline, start (sirf approved), progress, resume."""
import copy
import json
import re
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.core.config import settings
from app.services import long_pipeline as lp
from app.services import multitopic as mt
from app.services import multitopic_ai as ai
from app.services import multitopic_gen as gen
from app.services import multitopic_state as ms
from app.services.tts import pick_voice


class SuggestReq(BaseModel):
    main_topic: str
    n: int = 5
    existing: list[str] = Field(default_factory=list)
    language: str = "English"


class PlanReq(BaseModel):
    main_topic: str
    topics: list[str]
    minutes: int = 10
    language: str = "English"
    smart: bool = True


class OutlineReq(BaseModel):
    state: dict
    force: bool = False


class EditReq(BaseModel):
    state: dict
    topics: list[str] | None = None
    durations: list[int] | None = None
    title: str | None = None
    hook: str | None = None
    summaries: list[str] | None = None
    points: list[list[str]] | None = None
    approve: bool = False

class StartReq(BaseModel):
    state: dict
    channel_id: int | None = None
    voice: str | None = None


def _read(run, name):
    f = Path(run) / name
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None


def register_multi_routes(app: FastAPI, path, runner=None, lock=None, output_dir=None, client_factory=None):
    runner = runner or gen.default_multi_runner
    if lock is None:
        from app.services.production import JOB_LOCK as lock
    out_root = Path(output_dir) if output_dir else Path(settings.output_dir)

    def make_client():
        if client_factory:
            return client_factory()
        from app.services.long_script import make_client as mk
        return mk()

    def ai_call(fn):
        try:
            return fn()
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, f"AI could not respond: {exc}")

    def run_job(video_id, run_dir):
        with lock:
            try:
                db.transition(path, video_id, "generating", {"queued"})
                p = _read(run_dir, "long_params.json") or {}
                result = runner(run_dir=str(run_dir), voice=p.get("voice"), transition=0.4)
                db.finish_video(path, video_id, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, video_id, str(exc) or type(exc).__name__)

    def multi_video(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        if not v["run_dir"] or ms.load_state(v["run_dir"]) is None:
            raise HTTPException(404, "This is not a multi-topic video")
        return v

    @app.post("/multi/suggest")
    def multi_suggest(body: SuggestReq):
        topics = ai_call(lambda: ai.suggest_topics(make_client(), body.main_topic, body.n, body.existing,
                                                   body.language))
        return {"topics": topics}

    @app.post("/multi/plan")
    def multi_plan(body: PlanReq):
        if body.minutes not in mt.DURATIONS:
            raise HTTPException(422, "Duration must be 10, 15 or 20 minutes")

        def make():
            topics = mt.clean_topics(body.topics)
            plan = (ai.smart_plan(make_client(), body.main_topic, topics, body.minutes) if body.smart
                    else mt.build_plan(body.main_topic, topics, body.minutes))
            return ms.new_state(plan, body.language)
        return ai_call(make)

    @app.post("/multi/outline")
    def multi_outline(body: OutlineReq):
        state = body.state
        if state.get("outline") and not body.force:
            return state

        def make():
            outline = ai.build_outline(make_client(), ms.plan_of(state), state.get("language") or "English",
                                       force=True)
            return ms.set_outline(state, outline)
        return ai_call(make)

    @app.post("/multi/edit")
    def multi_edit(body: EditReq):
        """Plan ke waqt, outline edits aur approve (React page ke liye). State ki copy badalti hai."""
        state = copy.deepcopy(body.state)

        def norm(s):
            return " ".join(str(s or "").split())
        try:
            if body.topics is not None and body.durations is not None:
                titles = [t["title"] for t in state["topics"]]
                secs = [t["seconds"] for t in state["topics"]]
                if titles != list(body.topics) or secs != [int(d) for d in body.durations]:
                    ms.update_plan(state, list(body.topics), list(body.durations))
            o = state.get("outline")
            if o:
                if body.title is not None or body.hook is not None:
                    title = body.title if body.title is not None else o["title"]
                    hook = body.hook if body.hook is not None else o.get("hook", "")
                    if norm(title) != o["title"] or norm(hook) != o.get("hook", ""):
                        ms.edit_outline(state, title=title, hook=hook)
                points = body.points or []
                for i, s in enumerate(body.summaries or []):
                    t = state["outline"]["topics"][i]
                    pts = [norm(p) for p in points[i] if norm(p)] if i < len(points) else []
                    if norm(s) != t.get("summary", "") or (pts and pts != t.get("key_points")):
                        ms.edit_outline_topic(state, i, summary=s, key_points=pts or None)
            if body.approve:
                ms.approve(state)
            approved = ms.is_approved(state)
        except (ValueError, IndexError, KeyError, TypeError) as exc:
            raise HTTPException(422, str(exc))
        return {"state": state, "approved": bool(approved)}
    @app.post("/multi/start", status_code=202)
    def multi_start(body: StartReq, background: BackgroundTasks):
        state = body.state
        try:
            approved = ms.is_approved(state)
        except Exception:  # noqa: BLE001
            approved = False
        if not approved:
            raise HTTPException(409, "Outline is not approved yet. Approve it first.")
        channel = db.get_channel(path, body.channel_id) if body.channel_id is not None else None
        if body.channel_id is not None and channel is None:
            raise HTTPException(404, "Channel not found")
        language = state.get("language") or (channel["language"] if channel else "English")
        voice = body.voice or (channel["voice"] if channel else None)
        try:
            pick_voice(language, voice)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        topic = state["main_topic"]
        vid = db.create_job(path, body.channel_id, topic, language)
        slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:30] or "multi"
        run = out_root / "runs" / f"{time.strftime('%Y%m%d_%H%M%S')}_multi_{slug}"
        run.mkdir(parents=True, exist_ok=True)
        ms.save_state(run, state)
        (run / "long_params.json").write_text(json.dumps(
            {"topic": topic, "language": language, "minutes": state["minutes"], "voice": voice,
             "series_id": None, "episode": None, "multi": True}, ensure_ascii=False), encoding="utf-8")
        lp.write_progress(run, status="queued", stage="queued", pct=0)
        db.set_run_dir(path, vid, str(run))
        background.add_task(run_job, vid, str(run))
        return {"id": vid, "status": "queued"}

    @app.get("/videos/{video_id}/multi")
    def multi_detail(video_id: int):
        v = multi_video(video_id)
        state = ms.load_state(v["run_dir"])
        return {"id": video_id, "status": v["status"], "error": v["error"],
                "topics": gen.topic_status(v["run_dir"], state), "progress": lp.read_progress(v["run_dir"]),
                "outline": state.get("outline")}

    @app.post("/videos/{video_id}/multi/resume", status_code=202)
    def multi_resume(video_id: int, background: BackgroundTasks):
        v = multi_video(video_id)
        try:
            db.transition(path, video_id, "queued", {"failed", "needs_review"})
        except db.InvalidTransitionError as exc:
            raise HTTPException(409, str(exc))
        lp.write_progress(v["run_dir"], status="queued", error=None)
        background.add_task(run_job, video_id, v["run_dir"])
        return {"id": video_id, "status": "queued"}