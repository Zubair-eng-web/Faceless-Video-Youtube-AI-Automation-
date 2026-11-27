"""Repurposing routes: suggestions, clip katna, clip file dena."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core import db
from app.services import repurpose as rp


class CutBody(BaseModel):
    start: float
    end: float
    mode: str = "blur"


def register_repurpose_routes(app: FastAPI, path) -> None:
    def source(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        vp = v["video_path"]
        if not vp or not Path(vp).is_file() or not v["run_dir"]:
            raise HTTPException(409, "Video file or run folder is missing")
        return v, Path(vp), Path(v["run_dir"]) / "repurpose"

    @app.get("/videos/{video_id}/repurpose")
    def repurpose_info(video_id: int):
        v, src, out_dir = source(video_id)
        try:
            duration = float(rp.probe_video(src)["duration"])
        except Exception:  # noqa: BLE001
            duration = float(v["duration"] or 0)
        return {"video_id": video_id, "duration": round(duration, 1), "min_seconds": rp.MIN_SECONDS,
                "max_seconds": rp.MAX_SECONDS, "suggestions": rp.suggest_windows(duration),
                "clips": rp.list_clips(out_dir)}

    @app.post("/videos/{video_id}/repurpose", status_code=201)
    def repurpose_cut(video_id: int, body: CutBody):
        v, src, out_dir = source(video_id)
        try:
            return rp.cut_short(src, out_dir, body.start, body.end, body.mode)
        except rp.RepurposeError as exc:
            raise HTTPException(422, str(exc)) from exc
        except rp.VideoError as exc:
            raise HTTPException(500, str(exc)) from exc

    @app.get("/videos/{video_id}/repurpose/file/{name}")
    def repurpose_file(video_id: int, name: str):
        v, src, out_dir = source(video_id)
        if not rp.NAME_RE.match(name) or not (out_dir / name).is_file():
            raise HTTPException(404, "Clip not found")
        return FileResponse(out_dir / name, media_type="video/mp4")