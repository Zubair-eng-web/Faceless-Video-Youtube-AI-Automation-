"""Content Performance API: GET /performance, GET /performance/compare."""
from fastapi import FastAPI, HTTPException

from app.services import performance as perf


def register_performance_routes(app: FastAPI, path) -> None:
    @app.get("/performance")
    def performance_report(limit: int = 500):
        return perf.build_report(path, limit=max(1, min(limit, 1000)))

    @app.get("/performance/compare")
    def performance_compare(a: int, b: int):
        res = perf.compare(path, a, b)
        if res is None:
            raise HTTPException(404, "Video not found")
        return res
