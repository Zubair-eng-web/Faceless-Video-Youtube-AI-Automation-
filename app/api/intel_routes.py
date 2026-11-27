"""Research + thumbnail intelligence API.
POST /research/run, GET /research, POST /research/titles, GET /videos/{id}/thumbnail/check, GET /videos/{id}/thumbnail/ab"""
import json

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core import db
from app.services import thumb_check as tc
from app.services import topic_intel as ti


class ResearchBody(BaseModel):
    niche: str = Field(min_length=2, max_length=100)
    language: str = Field(default="English", max_length=30)


class TitlesBody(BaseModel):
    topic: str = Field(min_length=3, max_length=200)
    language: str = Field(default="English", max_length=30)


def register_intel_routes(app: FastAPI, path, client_factory=None, trend_fn=None, suggest_fn=None) -> None:
    ti.init_research(path)

    def client():
        if client_factory is not None:
            return client_factory()
        from app.services.gemini_client import make_gemini_client
        return make_gemini_client()

    @app.get("/research")
    def research_list(limit: int = 100):
        return {"items": ti.list_items(path, max(1, min(limit, 300)))}

    @app.post("/research/run")
    def research_run(body: ResearchBody):
        own = [v.get("title") or v.get("topic") or "" for v in db.list_videos(path, None, None, 200)]
        try:
            return ti.run_research(path, body.niche.strip(), body.language, client(), own, trend_fn, suggest_fn)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, "Research failed: " + (str(exc) or type(exc).__name__)[:200]) from exc

    @app.post("/research/titles")
    def research_titles(body: TitlesBody):
        try:
            return {"titles": ti.title_suggestions(body.topic.strip(), client(), body.language)}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, "Title suggestions failed: " + (str(exc) or type(exc).__name__)[:200]) from exc

    def video_or_404(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        return v

    @app.get("/videos/{video_id}/thumbnail/check")
    def thumb_check(video_id: int):
        v = video_or_404(video_id)
        if not v.get("thumbnail_path"):
            raise HTTPException(404, "This video has no thumbnail")
        text = None
        try:
            text = (json.loads(v["seo_json"]) if v.get("seo_json") else {}).get("thumbnail_text")
        except ValueError:
            pass
        return tc.check_thumbnail(v["thumbnail_path"], text)

    @app.get("/videos/{video_id}/thumbnail/ab")
    def thumb_ab_report(video_id: int):
        video_or_404(video_id)
        try:
            from app.services import thumb_ab
            return {"available": True, "report": thumb_ab.report(path, video_id)}
        except Exception as exc:  # noqa: BLE001
            return {"available": False, "reason": (str(exc) or "A/B data nahi mila")[:150]}