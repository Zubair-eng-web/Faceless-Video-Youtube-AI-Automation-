"""Performance API: GET /performance, GET /performance/compare?a=&b=. Insights purane POST /analytics/insights se."""
from fastapi import FastAPI, HTTPException

from app.core import db
from app.services import perf_intel as pi


def register_perf_routes(app: FastAPI, path) -> None:
    @app.get("/performance")
    def performance():
        return pi.build_overview(db.list_videos(path, "published", None, 200))

    @app.get("/performance/compare")
    def performance_compare(a: int, b: int):
        va, vb = db.get_video(path, a), db.get_video(path, b)
        if va is None or vb is None:
            raise HTTPException(404, "Video not found")
        return pi.compare(va, vb)