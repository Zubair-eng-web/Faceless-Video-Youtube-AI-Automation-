"""Video delete aur download routes."""
import re
import shutil
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.core import db
from app.core.config import BASE_DIR, settings

BUSY = {"queued", "generating", "publishing"}
LIVE = {"published", "scheduled"}


def output_root(root=None) -> Path:
    return Path(root or getattr(settings, "output_dir", None) or BASE_DIR / "output").resolve()


def remove_run_dir(video: dict, root: Path) -> bool:
    """Run folder sirf tab hatata hai jab wo output root ke andar ho."""
    if not video.get("run_dir"):
        return False
    run = Path(video["run_dir"]).resolve()
    if run == root or root not in run.parents or not run.is_dir():
        return False
    shutil.rmtree(run, ignore_errors=True)
    return True


def download_name(video: dict) -> str:
    base = re.sub(r"[^A-Za-z0-9 _-]+", "", video.get("title") or "").strip()[:80]
    return (base or f"video_{video['id']}") + ".mp4"


def register_video_manage_routes(app: FastAPI, path, output_dir=None) -> None:
    root = output_root(output_dir)

    @app.delete("/videos/{video_id}")
    def delete_video(video_id: int, force: bool = False, files: bool = True):
        video = db.get_video(path, video_id)
        if video is None:
            raise HTTPException(404, "Video not found")
        if video["status"] in BUSY:
            raise HTTPException(409, f"Status '{video['status']}' cannot be deleted in this status. Wait for it to finish.")
        if video["status"] in LIVE and not force:
            raise HTTPException(409, "This video is on YouTube. Delete only removes it from this app (force=true); it stays on YouTube.")
        removed = remove_run_dir(video, root) if files else False
        db.delete_video(path, video_id)
        return {"deleted": True, "id": video_id, "files_removed": removed,
                "youtube_untouched": bool(video.get("youtube_id"))}

    @app.get("/videos/{video_id}/download")
    def download_video(video_id: int):
        video = db.get_video(path, video_id)
        if video is None:
            raise HTTPException(404, "Video not found")
        if not video["video_path"] or not Path(video["video_path"]).exists():
            raise HTTPException(404, "Video file not found")
        return FileResponse(video["video_path"], media_type="video/mp4", filename=download_name(video))
