"""Task 118: Scene edit API (Short runs). Edits scene_edit.py/scene_render.py ke zariye, render background thread mein."""
import base64
import binascii
import json
import re
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.core import db
from app.services import scene_edit as se
from app.services import scene_render as sr
from app.api.video_routes import BUSY, output_root

MAX_UPLOAD_MB = 100
JOB_FILE = "scene_rerender.json"
_RUNNING: set = set()
_LOCK = threading.Lock()


class MoveBody(BaseModel):
    number: int
    position: int


class NumberBody(BaseModel):
    number: int


class SwapBody(BaseModel):
    a: int
    b: int


class ReplaceBody(BaseModel):
    number: int
    filename: str
    data_base64: str
    license: str
    owner_confirmed: bool = False
    author: str = ""


def _job(run: Path) -> dict:
    if str(run) in _RUNNING:
        return {"state": "running", "message": "Render chal raha hai"}
    try:
        data = json.loads((run / JOB_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "idle", "message": ""}
    if data.get("state") == "running":
        return {"state": "failed", "message": "Render beech mein ruk gaya (server restart?)"}
    return data


def _write_job(run: Path, state: str, message: str = "") -> None:
    (run / JOB_FILE).write_text(json.dumps({"state": state, "message": message}), encoding="utf-8")


def register_scene_routes(app: FastAPI, path, output_dir=None) -> None:
    root = output_root(output_dir)

    def run_of(video_id: int, allow_busy: bool = False) -> Path:
        video = db.get_video(path, video_id)
        if video is None:
            raise HTTPException(404, "Video not found")
        if video["status"] in BUSY and not allow_busy:
            raise HTTPException(409, "Scene editing is not allowed in status '%s'" % video["status"])
        if not video.get("run_dir"):
            raise HTTPException(404, "Run folder not found")
        run = Path(video["run_dir"]).resolve()
        if run == root or root not in run.parents or not run.is_dir():
            raise HTTPException(404, "Run folder not found")
        return run

    def guard(run: Path) -> None:
        if str(run) in _RUNNING:
            raise HTTPException(409, "A render is running. Wait for it to finish.")

    def edit(video_id: int, fn, *args):
        run = run_of(video_id)
        guard(run)
        try:
            fn(run, *args)
        except se.SceneEditError as exc:
            raise HTTPException(400, str(exc))
        return view(run)

    def view(run: Path) -> dict:
        try:
            board, clips = se.load_state(run)
        except se.SceneEditError as exc:
            raise HTTPException(400, str(exc))
        return {
            "scenes": [s.model_dump() for s in board.scenes],
            "clips": [{"scene_number": c.scene_number, "provider": c.provider, "author": c.author,
                       "license": c.license, "duration": c.duration, "path": Path(c.path).name}
                      for c in clips],
            "settings": sr.load_settings(run),
            "transition_types": list(sr.TRANSITION_TYPES),
            "job": _job(run),
        }

    @app.get("/videos/{video_id}/scenes")
    def get_scenes(video_id: int):
        return view(run_of(video_id, allow_busy=True))

    @app.post("/videos/{video_id}/scenes/move")
    def move(video_id: int, body: MoveBody):
        return edit(video_id, se.move_scene, body.number, body.position)

    @app.post("/videos/{video_id}/scenes/duplicate")
    def duplicate(video_id: int, body: NumberBody):
        return edit(video_id, se.duplicate_scene, body.number)

    @app.post("/videos/{video_id}/scenes/delete")
    def delete(video_id: int, body: NumberBody):
        return edit(video_id, se.delete_scene, body.number)

    @app.post("/videos/{video_id}/scenes/swap")
    def swap(video_id: int, body: SwapBody):
        return edit(video_id, se.swap_clips, body.a, body.b)

    @app.post("/videos/{video_id}/scenes/settings")
    def settings_update(video_id: int, body: dict):
        run = run_of(video_id)
        guard(run)
        try:
            sr.update_settings(run, **body)
        except se.SceneEditError as exc:
            raise HTTPException(400, str(exc))
        return view(run)

    @app.post("/videos/{video_id}/scenes/replace-clip")
    def replace(video_id: int, body: ReplaceBody):
        run = run_of(video_id)
        guard(run)
        ext = Path(body.filename).suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{2,5}", ext):
            raise HTTPException(400, "Unsupported file type")
        try:
            raw = base64.b64decode(body.data_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(400, "Invalid file data")
        if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(413, "File is larger than %s MB" % MAX_UPLOAD_MB)
        folder = run / "custom_uploads"
        folder.mkdir(exist_ok=True)
        tmp = folder / ("upload_%d%s" % (body.number, ext))
        tmp.write_bytes(raw)
        try:
            result = sr.replace_clip(run, body.number, tmp, body.license,
                                     owner_confirmed=body.owner_confirmed, author=body.author)
        except se.SceneEditError as exc:
            raise HTTPException(400, str(exc))
        finally:
            tmp.unlink(missing_ok=True)
        out = view(run)
        out["warning"] = result.get("warning")
        return out

    @app.post("/videos/{video_id}/scenes/render")
    def render(video_id: int):
        run = run_of(video_id)
        with _LOCK:
            if str(run) in _RUNNING:
                raise HTTPException(409, "A render is already running")
            _RUNNING.add(str(run))
        _write_job(run, "running", "Render shuru")

        def work():
            try:
                se.rerender(run)
                _write_job(run, "done", "Render mukammal")
            except Exception as exc:  # noqa: BLE001
                _write_job(run, "failed", str(exc)[:500])
            finally:
                _RUNNING.discard(str(run))

        threading.Thread(target=work, daemon=True).start()
        return {"started": True}
