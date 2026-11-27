"""Storyboard intelligence API: GET /videos/{id}/storyboard/analysis, POST /videos/{id}/storyboard/annotate.
Editing purane POST /videos/{id}/redo se hoti hai."""
from fastapi import FastAPI, HTTPException

from app.core import db
from app.services import story_intel as si


def register_story_intel_routes(app: FastAPI, path, client_factory=None) -> None:
    def board_for(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        board = si.load_storyboard(v.get("run_dir"))
        if board is None:
            raise HTTPException(404, "storyboard.json not found (only Short runs have it)")
        return v, board

    @app.get("/videos/{video_id}/storyboard/analysis")
    def analysis(video_id: int):
        v, board = board_for(video_id)
        out = si.analyze(board)
        out["annotations"] = si.load_annotations(v["run_dir"])
        out["status"] = v["status"]
        return out

    @app.post("/videos/{video_id}/storyboard/annotate")
    def annotate(video_id: int):
        v, _ = board_for(video_id)
        try:
            if client_factory is not None:
                client = client_factory()
            else:
                from app.services.gemini_client import make_gemini_client
                client = make_gemini_client()
            return si.annotate(v["run_dir"], client)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, "Gemini annotation failed: " + (str(exc) or type(exc).__name__)[:200]) from exc