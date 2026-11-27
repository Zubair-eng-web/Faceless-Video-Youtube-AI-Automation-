"""Job control API: /jobs/status, /jobs/{id}/cancel, /jobs/cleanup."""
from fastapi import FastAPI, HTTPException

from app.core import db
from app.core.context import scoped_user_id
from app.services import jobcontrol as jc


def register_job_routes(app: FastAPI, path, *_args, **_kw) -> None:
    @app.get("/jobs/status")
    def job_status():
        return jc.status()

    @app.post("/jobs/{video_id}/cancel")
    def cancel_job(video_id: int):
        video = db.get_video(path, video_id)
        if video is None:
            raise HTTPException(404, "Video not found")
        state = video["status"]
        if state == "queued":
            jc.request_cancel(video_id)
            db.fail_video(path, video_id, "User ne cancel kiya")
            return {"id": video_id, "cancelled": True, "mode": "queued"}
        if state == "generating":
            jc.request_cancel(video_id)
            return {"id": video_id, "cancelled": False, "requested": True,
                    "note": "Cancel ki darkhwast darj hui; chalti job agle checkpoint par ruk jayegi"}
        raise HTTPException(409, f"Status '{state}' cannot be cancelled in this status")

    @app.post("/jobs/cleanup")
    def cleanup(dry_run: bool = True):
        if scoped_user_id() is not None:
            raise HTTPException(403, "Only an admin can clean temp files")
        return jc.cleanup_temp(dry_run=dry_run)