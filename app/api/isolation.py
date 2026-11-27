"""Har request ko login user ke daire mein chalana aur dusron ki rows band karna."""
import re

from fastapi.responses import JSONResponse

from app.core import db, db_users
from app.core.context import CURRENT_USER

VIDEO_PATH = re.compile(r"^/videos/(\d+)(/|$)")
CHANNEL_PATH = re.compile(r"^/channels/(\d+)(/|$)")
ADMIN_ONLY = ("/settings",)


def install_isolation(app, path):
    seen = set()

    @app.middleware("http")
    async def _isolate(request, call_next):
        user = getattr(request.state, "user", None)
        if user is None:  # login band hai
            return await call_next(request)
        token = CURRENT_USER.set(user)
        try:
            if user.get("role") != "admin":
                p = request.url.path
                if p.startswith(ADMIN_ONLY):
                    return JSONResponse({"detail": "Admin only"}, status_code=403)
                m = VIDEO_PATH.match(p)
                if m and db.get_video(path, int(m.group(1))) is None:
                    return JSONResponse({"detail": "Video not found"}, status_code=404)
                m = CHANNEL_PATH.match(p)
                if m and db.get_channel(path, int(m.group(1))) is None:
                    return JSONResponse({"detail": "Channel not found"}, status_code=404)
            if user.get("id") not in seen:
                db_users.ensure_user(path, user)
                seen.add(user.get("id"))
            return await call_next(request)
        finally:
            CURRENT_USER.reset(token)
