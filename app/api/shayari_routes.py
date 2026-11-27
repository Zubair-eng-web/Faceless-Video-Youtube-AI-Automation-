"""Shayari Studio ke API routes (Task 95; AI Draft routes Step 115k)."""
import base64
import re
from pathlib import Path

from fastapi import BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from app import pipeline as pipeline_mod
from app.core import db
from app.services import shayari_checklist as checklist
from app.services import shayari_core as core
from app.services import shayari_draft as sd
from app.services import shayari_pronounce as pron
from app.services import shayari_text as text_mod
from app.services.production import JOB_LOCK

PREVIEW_PATH = "output/shayari_preview/pronounce_api.mp3"
DRAFT_NAME = re.compile(r"^\d{8}_\d{6}_\d{2}\.json$")
MAX_DRAFT_TEXT = sd.MAX_COUPLETS * 2 * (sd.MAX_LINE_CHARS + 1)


class ShayariRequest(BaseModel):
    text: str = Field(min_length=1, max_length=text_mod.MAX_CHARS)
    language: str | None = None
    title: str = ""
    unit: str = "auto"
    rights: dict = Field(default_factory=dict)
    channel_id: int | None = None
    voice: str | None = None
    gender: str = "male"
    visual_mode: str | None = None
    style: str = "tarannum"


class TickBody(BaseModel):
    done: bool = True


class DraftRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=sd.MAX_TOPIC)
    language: str = "Urdu"
    couplets: int = 4
    emotion: str = ""
    radeef: str = ""
    qafiya: str = ""


class RhymeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=max(text_mod.MAX_CHARS, MAX_DRAFT_TEXT))
    mode: str = "ghazal"


class DraftSaveRequest(BaseModel):
    draft: dict
    text: str = Field(min_length=1, max_length=MAX_DRAFT_TEXT)


class PronounceRequest(BaseModel):
    text: str = Field(min_length=1, max_length=sd.MAX_PREVIEW_CHARS)
    language: str = "Urdu"


class RuleRequest(BaseModel):
    word: str = Field(min_length=1, max_length=60)
    spelling: str = Field(min_length=1, max_length=60)


def default_runner(**kw):
    import httpx
    from app.services.shayari_pipeline import run_shayari_pipeline
    with httpx.Client(timeout=60) as http:
        return run_shayari_pipeline(kw.pop("text"), http=http, progress=lambda m: print(m, flush=True), **kw)


def register_shayari_routes(app, path, runner=None, draft_client=None, synth=None, preview_path=PREVIEW_PATH) -> None:
    run = runner or default_runner

    def gate():
        try:
            core.require_enabled()
        except core.ShayariDisabledError as exc:
            raise HTTPException(403, str(exc))

    def prepared(body):
        try:
            return text_mod.build_poem(body.text, body.language, body.rights, body.title, body.unit)
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    def run_job(video_id, body):
        with JOB_LOCK:
            try:
                db.transition(path, video_id, "generating", {"queued"})
                pipeline_mod.LAST_RUN_DIR = None
                result = run(text=body.text, language=body.language, rights=body.rights, title=body.title,
                             unit=body.unit, voice=body.voice, gender=body.gender,
                             visual_mode=body.visual_mode, style=body.style, db_path=path, video_id=video_id)
                db.finish_video(path, video_id, result)
            except Exception as exc:  # noqa: BLE001
                db.fail_video(path, video_id, str(exc) or type(exc).__name__)
                if pipeline_mod.LAST_RUN_DIR:
                    db.set_run_dir(path, video_id, pipeline_mod.LAST_RUN_DIR)

    def video_or_404(video_id):
        video = db.get_video(path, video_id)
        if video is None or not video["run_dir"]:
            raise HTTPException(404, "Video not found")
        return video

    def voice_lang(language):
        if language not in sd.VOICES:
            raise HTTPException(422, "Language must be one of: " + ", ".join(sd.VOICES))

    @app.get("/shayari/videos")
    def list_shayari_videos():
        gate()
        out = []
        for v in db.list_videos(path, None, None, 200):
            if v["run_dir"] and (Path(v["run_dir"]) / core.POEM_FILE).is_file():
                out.append({"id": v["id"], "title": v["title"] or v["topic"], "status": v["status"],
                            "error": v["error"], "run_dir": v["run_dir"]})
        return out

    @app.post("/shayari/analyze")
    def analyze(body: ShayariRequest):
        gate()
        poem = prepared(body)
        return {"language": poem["language"], "detected": poem["detected"], "stats": poem["stats"],
                "warnings": poem["warnings"], "rights_check": poem["rights_check"], "units": len(poem["units"])}

    @app.post("/shayari/generate", status_code=202)
    def generate(body: ShayariRequest, background: BackgroundTasks):
        gate()
        poem = prepared(body)
        try:
            text_mod.assert_ready(poem)
        except core.ShayariError as exc:
            raise HTTPException(422, str(exc))
        if poem["stats"]["est_seconds"] > core.SHORT_MAX_SECONDS:
            raise HTTPException(422, "Shayari is longer than %d seconds. Shorten it." % core.SHORT_MAX_SECONDS)
        if body.channel_id is not None and db.get_channel(path, body.channel_id) is None:
            raise HTTPException(404, "Channel not found")
        topic = poem["title"] or poem["units"][0]["lines"][0][:60]
        video_id = db.create_job(path, body.channel_id, topic, poem["language"])
        background.add_task(run_job, video_id, body)
        return {"id": video_id, "status": "queued"}

    @app.get("/shayari/{video_id}/checklist")
    def get_checklist(video_id: int):
        gate()
        video = video_or_404(video_id)
        try:
            return checklist.build_checklist(path, video["run_dir"])
        except core.ShayariError as exc:
            raise HTTPException(404, str(exc))

    @app.post("/shayari/{video_id}/checklist/{key}")
    def tick(video_id: int, key: str, body: TickBody):
        gate()
        video = video_or_404(video_id)
        try:
            checklist.set_tick(video["run_dir"], key, body.done)
            return checklist.build_checklist(path, video["run_dir"])
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        except core.ShayariError as exc:
            raise HTTPException(404, str(exc))

    # ---- Step 115k: AI Draft ----
    @app.post("/shayari/draft")
    def make_draft(body: DraftRequest):
        gate()
        try:
            return sd.generate_draft(body.topic, body.language, body.couplets, body.emotion,
                                     body.radeef, body.qafiya, client=draft_client)
        except sd.DraftError as exc:
            raise HTTPException(422, str(exc))
        except core.ShayariDisabledError as exc:
            raise HTTPException(403, str(exc))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, "Could not create AI draft: %s" % (str(exc) or type(exc).__name__))

    @app.post("/shayari/rhyme")
    def rhyme(body: RhymeRequest):
        gate()
        try:
            return sd.analyze_rhyme(body.text, body.mode)
        except sd.DraftError as exc:
            raise HTTPException(422, str(exc))

    @app.post("/shayari/drafts")
    def save_draft(body: DraftSaveRequest):
        gate()
        d = body.draft
        lines = [x.strip() for x in body.text.splitlines() if x.strip()]
        if not lines:
            raise HTTPException(422, "Draft is empty")
        if d.get("language") not in sd.DRAFT_LANGUAGES:
            raise HTTPException(422, "Draft language is invalid")
        saved = {k: d.get(k) for k in ("topic", "language", "emotion", "title", "rhyme", "warnings", "generated_at")}
        saved.update(origin="ai_generated", original_declared=False, notice=sd.NOTICE,
                     text="\n".join(lines), lines=lines, edited=lines != list(d.get("lines") or []))
        out = sd.save_draft(saved, sd.DRAFTS_DIR)
        return {"name": Path(out).name, "edited": saved["edited"]}

    @app.get("/shayari/drafts")
    def list_drafts():
        gate()
        return [{"name": Path(x["path"]).name, "title": x["title"], "language": x["language"],
                 "generated_at": x["generated_at"]} for x in sd.list_drafts(sd.DRAFTS_DIR)]

    @app.get("/shayari/drafts/{name}")
    def open_draft(name: str):
        gate()
        if not DRAFT_NAME.match(name):
            raise HTTPException(404, "Draft not found")
        f = Path(sd.DRAFTS_DIR) / name
        d = core.read_json(f) if f.is_file() else None
        if not isinstance(d, dict):
            raise HTTPException(404, "Draft not found")
        return d

    @app.post("/shayari/pronounce")
    def pronounce(body: PronounceRequest):
        gate()
        voice_lang(body.language)
        try:
            return sd.pronounce_preview(body.text, body.language)
        except sd.DraftError as exc:
            raise HTTPException(422, str(exc))

    @app.post("/shayari/pronounce/audio")
    def pronounce_audio(body: PronounceRequest):
        gate()
        voice_lang(body.language)
        try:
            prev = sd.pronounce_preview(body.text, body.language)
            out = sd.synthesize_preview(prev["spoken_text"], body.language, preview_path, synth=synth)
        except sd.DraftError as exc:
            raise HTTPException(422, str(exc))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, "Could not create audio: %s" % (str(exc) or type(exc).__name__))
        return {"spoken_text": prev["spoken_text"], "format": "audio/mpeg",
                "audio_b64": base64.b64encode(Path(out).read_bytes()).decode("ascii")}

    @app.post("/shayari/pronounce/rule")
    def add_rule(body: RuleRequest):
        gate()
        try:
            pron.add_rule(body.word.strip(), body.spelling.strip())
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc) or type(exc).__name__)
        return {"ok": True}