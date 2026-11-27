"""GET /cost/breakdown: per-channel aur per-video estimate."""
from fastapi import FastAPI

from app.services import cost_breakdown as cb


def register_cost_routes(app: FastAPI, path) -> None:
    @app.get("/cost/breakdown")
    def cost_breakdown():
        return cb.build(path)