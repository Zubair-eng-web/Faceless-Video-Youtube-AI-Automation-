"""Audio Lab API: POST /videos/{id}/audio-lab/run, GET /videos/{id}/audio-lab, POST /audio-lab/validate-upload."""
import base64
import binascii
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.services import audio_lab as al

MAX_UPLOAD_BYTES = 25 * 1024 * 1024


class UploadBody(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    data_base64: str = Field(min_length=4, max_length=36_000_000)


def register_audio_lab_routes(app: FastAPI, path) -> None:
    def video_or_404(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        if not v.get("run_dir") or not Path(v["run_dir"]).is_dir():
            raise HTTPException(404, "Run folder not found for this video")
        return v

    @app.post("/videos/{video_id}/audio-lab/run")
    def run_lab(video_id: int):
        v = video_or_404(video_id)
        return al.run_lab(v["run_dir"])

    @app.get("/videos/{video_id}/audio-lab")
    def saved(video_id: int):
        v = video_or_404(video_id)
        return al.load_saved(v["run_dir"]) or {"available": False, "reason": "Abhi check nahi chala. Run check dabayein."}

    @app.post("/audio-lab/validate-upload")
    def validate_upload(body: UploadBody):
        suffix = Path(body.filename).suffix.lower()
        if suffix not in al.AUDIO_EXT:
            raise HTTPException(422, "Sirf audio files: " + ", ".join(sorted(al.AUDIO_EXT)))
        try:
            data = base64.b64decode(body.data_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(422, "Invalid file data")
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "File is larger than 25 MB")
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / ("upload" + suffix)
            f.write_bytes(data)
            return al.analyze_audio(f)