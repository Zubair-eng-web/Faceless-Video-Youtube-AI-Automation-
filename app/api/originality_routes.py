"""Originality check ke routes: POST/GET /videos/{id}/originality."""
from fastapi import FastAPI, HTTPException

from app.core import db
from app.services import originality
from app.services.gemini_client import GeminiError, make_gemini_client


def register_originality_routes(app: FastAPI, path) -> None:
    @app.post("/videos/{video_id}/originality")
    def run_originality(video_id: int):
        video = db.get_video(path, video_id)
        if video is None:
            raise HTTPException(404, "Video not found")
        try:
            return originality.check_originality(dict(video), make_gemini_client())
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        except GeminiError as exc:
            raise HTTPException(502, str(exc))

    @app.get("/videos/{video_id}/originality")
    def get_originality(video_id: int):
        video = db.get_video(path, video_id)
        if video is None:
            raise HTTPException(404, "Video not found")
        report = originality.load_report(video["run_dir"])
        if report is None:
            raise HTTPException(404, "Originality check has not been run yet")
        return report