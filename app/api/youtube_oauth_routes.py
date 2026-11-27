"""Dashboard ke liye YouTube connect routes. Callback par login nahi (state hi suraksha hai)."""
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse

from app.api.auth import load_env
from app.core import db
from app.services import youtube_web
from app.services.youtube import YouTubeError, is_connected


def install_youtube_oauth(app, path, web=youtube_web, tokens_dir=None):
    def _own(channel_id):
        ch = db.get_channel(path, channel_id)  # user ke context se filter hota hai
        if ch is None:
            raise HTTPException(404, "Channel not found")
        return ch

    @app.post("/channels/{channel_id}/youtube/connect")
    def connect(channel_id: int, request: Request):
        _own(channel_id)
        user = getattr(request.state, "user", None) or {}
        try:
            return {"url": web.start(channel_id, user.get("id"))}
        except YouTubeError as exc:
            raise HTTPException(400, str(exc))

    @app.get("/channels/{channel_id}/youtube/status")
    def status(channel_id: int):
        _own(channel_id)
        return {"connected": is_connected(channel_id, tokens_dir)}

    @app.get("/youtube/oauth/callback")
    def callback(code: str = "", state: str = "", error: str = ""):
        base = (load_env("DASHBOARD_URL") or "http://localhost:8501").rstrip("/")
        if error or not code or not state:
            return RedirectResponse(f"{base}/?yt=error")
        try:
            web.finish(code, state)
        except Exception:
            return RedirectResponse(f"{base}/?yt=error")
        return RedirectResponse(f"{base}/?yt=ok")
