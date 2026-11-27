"""Create Studio API: POST /create/image, /create/content, /create/thumbnail, GET /create/file/{name}."""
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core import db
from app.services import create_studio as cs


class ImageBody(BaseModel):
    prompt: str = Field(min_length=3, max_length=500)


class ContentBody(BaseModel):
    kind: str = Field(pattern="^(description|post|script)$")
    topic: str = Field(min_length=3, max_length=300)
    language: str = Field(default="English", max_length=30)


class ThumbBody(BaseModel):
    video_id: int
    text: str = Field(min_length=1, max_length=80)
    at_seconds: float = Field(default=2.0, ge=0, le=3600)
    wide: bool = True


def register_create_routes(app: FastAPI, path, client_factory=None, image_fn=None, base=None) -> None:
    def client():
        if client_factory is not None:
            return client_factory()
        from app.services.gemini_client import make_gemini_client
        return make_gemini_client()

    def guard(fn):
        try:
            return fn()
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, (str(exc) or type(exc).__name__)[:200]) from exc

    @app.post("/create/image")
    def create_image(body: ImageBody):
        return guard(lambda: cs.make_image(body.prompt, base, image_fn))

    @app.post("/create/content")
    def create_content(body: ContentBody):
        return guard(lambda: cs.make_content(body.kind, body.topic, body.language, client()))

    @app.post("/create/thumbnail")
    def create_thumbnail(body: ThumbBody):
        v = db.get_video(path, body.video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        return guard(lambda: cs.make_custom_thumbnail(v.get("video_path"), body.text, base, body.at_seconds, body.wide))

    @app.get("/create/file/{name}")
    def create_file(name: str):
        f = cs.safe_file(name, base)
        if f is None:
            raise HTTPException(404, "File not found")
        return FileResponse(str(f))