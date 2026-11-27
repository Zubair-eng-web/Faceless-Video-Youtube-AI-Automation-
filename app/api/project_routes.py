"""My Projects API: list, drafts, rename, duplicate."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.core import db
from app.services import projects as P


class DraftBody(BaseModel):
    title: str = ""
    kind: str = "short"
    topic: str
    language: str = "English"
    seconds: int = 40
    minutes: float = 10.0
    channel_id: int | None = None


class RenameBody(BaseModel):
    title: str


def _call(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except db.NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


def register_project_routes(app: FastAPI, path, *_args, **_kw) -> None:
    @app.get("/projects")
    def list_projects(q: str = "", bucket: str = "", kind: str = ""):
        return _call(P.list_projects, path, q, bucket, kind)

    @app.post("/projects/drafts")
    def create_draft(body: DraftBody):
        return _call(P.create_draft, path, body.title, body.kind, body.topic, body.language,
                     body.seconds, body.minutes, body.channel_id)

    @app.delete("/projects/drafts/{draft_id}")
    def delete_draft(draft_id: int):
        _call(P.delete_draft, path, draft_id)
        return {"deleted": True, "id": draft_id}

    @app.post("/projects/{ref}/rename")
    def rename(ref: str, body: RenameBody):
        return {"title": _call(P.rename, path, ref, body.title)}

    @app.post("/projects/{ref}/duplicate")
    def duplicate(ref: str):
        return _call(P.duplicate, path, ref)

    try:  # Task 103 ke job routes (file ho to khud judte hain)
        from app.api.job_routes import register_job_routes
    except ImportError:
        return
    register_job_routes(app, path)