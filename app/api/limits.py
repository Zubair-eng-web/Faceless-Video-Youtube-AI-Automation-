"""Limits ka API: video banane se pehle roz ki limit check, aur /limits routes."""
import re

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core import db_limits

CREATE_PATHS = (re.compile(r"^/generate$"), re.compile(r"^/long/generate$"),
                re.compile(r"^/channels/\d+/variations$"))


class LimitsIn(BaseModel):
    daily_videos: int = Field(ge=0, le=100)
    daily_gemini: int = Field(ge=0, le=10000)


def install_limits(app, path):
    @app.middleware("http")
    async def _limits(request, call_next):
        user = getattr(request.state, "user", None)
        if request.method == "POST" and user is not None \
                and any(p.match(request.url.path) for p in CREATE_PATHS):
            q = db_limits.check_video_quota(path, user)
            if not q["ok"]:
                return JSONResponse(
                    {"detail": f"Aaj ki video limit khatam ({q['used']}/{q['limit']}). Kal dobara koshish karein."},
                    status_code=429)
        return await call_next(request)

    @app.get("/limits/me")
    def my_limits(request: Request):
        user = getattr(request.state, "user", None)
        if db_limits.is_unlimited(user):
            return {"unlimited": True}
        lim = db_limits.get_limits(path, user["id"])
        return {"unlimited": False, **lim,
                "videos_today": db_limits.videos_today(path, user["id"]),
                "gemini_today": db_limits.gemini_today(path, user["id"])}

    @app.put("/limits/{user_id}")
    def set_user_limits(user_id: str, body: LimitsIn, request: Request):
        user = getattr(request.state, "user", None) or {}
        if user.get("role") != "admin":
            raise HTTPException(403, "Admin only")
        return db_limits.set_limits(path, user_id, body.daily_videos, body.daily_gemini)
