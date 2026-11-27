"""Story-to-Video API (Task 105): analyze, generate, progress, resume."""
import json
import re
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.core.config import settings
from app.services import long_pipeline as lp
from app.services import story_data as sd
from app.services import story_pipeline as sp
from app.services.long_script import LongConfig
from app.services.tts import pick_voice


class CharacterIn(BaseModel):
    name: str = Field(min_length=1)
    role: str = ""
    description: str = ""
    voice: str = ""


class LocationIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""


class StoryIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=50, max_length=200000)
    language: str | None = None
    characters: list[CharacterIn] = Field(default_factory=list)
    locations: list[LocationIn] = Field(default_factory=list)
    scene_words: int = Field(60, ge=20, le=120)


class StoryGenerate(StoryIn):
    channel_id: int | None = None
    voice: str | None = None
    chapters: list[int] | None = None
    rights_confirmed: bool = False


def _read(run, name):
    f = Path(run) / name
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None


def make_story(body: StoryIn) -> sd.Story:
    return sd.build_story(body.title, body.text, body.language or "English",
                          characters=[sd.Character(**c.model_dump()) for c in body.characters],
                          locations=[sd.Location(**l.model_dump()) for l in body.locations],
                          max_scene_words=body.scene_words)


def register_story_routes(app: FastAPI, path, runner=None, lock=None, output_dir=None):
    runner = runner or sp.default_story_runner
    if lock is None:
        from app.services.production import JOB_LOCK as lock
    out_root = Path(output_dir) if output_dir else Path(settings.output_dir)

    def run_job(video_id, run_dir):
        with lock:
            try:
                db.transition(path, video_id, "generating", {"queued"})
                p = _read(run_dir, "long_params.json") or {}
                result = runner(run_dir=str(run_dir), voice=p.get("voice"), transition=0.4)
                db.finish_video(path, video_id, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, video_id, str(exc) or type(exc).__name__)

    def story_video(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        if not v["run_dir"] or not (Path(v["run_dir"]) / sd.STORY_FILE).is_file():
            raise HTTPException(404, "This is not a story video")
        return v

    @app.post("/story/analyze")
    def story_analyze(body: StoryIn):
        story, cfg = make_story(body), LongConfig.from_env()
        stats = sd.story_stats(story)
        if not stats["scenes"]:
            raise HTTPException(422, "No scenes found in the story")
        return {"stats": stats, "narration_scenes": sp.estimate_scenes(story, cfg),
                "minutes": round(stats["words"] / cfg.words_per_minute, 1),
                "chapters": [{"number": c.number, "title": c.title, "summary": c.summary, "scenes": len(c.scenes)}
                             for c in story.chapters],
                "parts": sp.parts_for(story, cfg)}

    @app.post("/story/generate", status_code=202)
    def story_generate(body: StoryGenerate, background: BackgroundTasks):
        if not body.rights_confirmed:
            raise HTTPException(422, "Confirm you have the rights to this story (your own or permitted to use)")
        channel = db.get_channel(path, body.channel_id) if body.channel_id is not None else None
        if body.channel_id is not None and channel is None:
            raise HTTPException(404, "Channel not found")
        language = body.language or (channel["language"] if channel else "English")
        voice = body.voice or (channel["voice"] if channel else None)
        try:
            pick_voice(language, voice)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        body.language = language
        story, cfg = make_story(body), LongConfig.from_env()
        parts = sp.parts_for(story, cfg)
        nums = None
        if body.chapters:
            nums = sorted(set(body.chapters))
            if not set(nums) <= {c.number for c in story.chapters}:
                raise HTTPException(422, "Invalid chapter number")
            story.parts_total = len(parts) or 1
            story.part = (parts.index(nums) + 1) if nums in parts else 1
        pieces = sp.estimate_scenes(story, cfg, nums)
        words = sum(len(s.text.split()) for c in story.chapters if nums is None or c.number in nums for s in c.scenes)
        if words < 40:
            raise HTTPException(422, "Story is too short")
        if pieces > cfg.max_scenes:
            raise HTTPException(422, f"Story is too long ({pieces} scenes, limit {cfg.max_scenes}). "
                                     f"Check the parts in /story/analyze and send chapters to build one part at a time.")
        vid = db.create_job(path, body.channel_id, body.title.strip(), language)
        slug = re.sub(r"[^a-z0-9]+", "_", body.title.lower()).strip("_")[:30] or "story"
        run = out_root / "runs" / f"{time.strftime('%Y%m%d_%H%M%S')}_story_{slug}"
        run.mkdir(parents=True, exist_ok=True)
        sd.save_story(run, story)
        (run / "long_params.json").write_text(json.dumps(
            {"topic": body.title.strip(), "language": language, "minutes": round(words / cfg.words_per_minute, 2),
             "voice": voice, "series_id": None, "episode": None, "story": True, "chapters": nums},
            ensure_ascii=False), encoding="utf-8")
        lp.write_progress(run, status="queued", stage="queued", pct=0)
        db.set_run_dir(path, vid, str(run))
        background.add_task(run_job, vid, str(run))
        return {"id": vid, "status": "queued", "narration_scenes": pieces}

    @app.get("/videos/{video_id}/story")
    def story_detail(video_id: int):
        v = story_video(video_id)
        story = sd.load_story(v["run_dir"])
        params = _read(v["run_dir"], "long_params.json") or {}
        return {"id": video_id, "status": v["status"], "error": v["error"],
                "progress": lp.read_progress(v["run_dir"]), "chapters": params.get("chapters"),
                "stats": sd.story_stats(story) if story else None,
                "title": story.title if story else None}

    @app.post("/videos/{video_id}/story/resume", status_code=202)
    def story_resume(video_id: int, background: BackgroundTasks):
        v = story_video(video_id)
        try:
            db.transition(path, video_id, "queued", {"failed", "needs_review"})
        except db.InvalidTransitionError as exc:
            raise HTTPException(409, str(exc))
        lp.write_progress(v["run_dir"], status="queued", error=None)
        background.add_task(run_job, video_id, v["run_dir"])
        return {"id": video_id, "status": "queued"}