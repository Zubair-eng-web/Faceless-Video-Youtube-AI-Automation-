"""GET /usage: Gemini aur YouTube quota ka khulasa."""
from fastapi import FastAPI

from app.services.usage import usage_summary


def register_usage_routes(app: FastAPI, path) -> None:
    @app.get("/usage")
    def get_usage():
        return usage_summary(path)