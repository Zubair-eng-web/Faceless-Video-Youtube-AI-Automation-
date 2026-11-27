"""System Health: FFmpeg, database, Telegram, jobs/resources aur recent errors (sirf padhta hai)."""
import shutil
import sqlite3
import subprocess

from fastapi import FastAPI

from app.core import db
from app.services import jobcontrol as jc
from app.services import notify


def _tool(name):
    exe = shutil.which(name)
    if not exe:
        return {"ok": False, "detail": "PATH mein nahi mila"}
    try:
        r = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=10)
        first = (r.stdout or "").splitlines()[0] if r.stdout else ""
        return {"ok": r.returncode == 0, "detail": first[:90]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)[:90]}


def _database(path):
    try:
        con = sqlite3.connect(path)
        try:
            con.execute("SELECT 1").fetchone()
        finally:
            con.close()
        return {"ok": True, "detail": "database khul raha hai"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)[:90]}


def register_system_routes(app: FastAPI, path) -> None:
    @app.get("/system/health")
    def system_health():
        try:
            jobs = jc.status()
        except Exception as exc:  # noqa: BLE001
            jobs = {"error": str(exc)[:120]}
        errors = []
        try:
            for v in db.list_videos(path, "failed", None, 10):
                errors.append({"id": v["id"], "title": v["title"] or v["topic"], "error": v["error"],
                               "updated_at": v["updated_at"]})
        except Exception:  # noqa: BLE001
            pass
        return {"ffmpeg": _tool("ffmpeg"), "ffprobe": _tool("ffprobe"), "database": _database(path),
                "telegram": {"configured": notify.configured()}, "jobs": jobs, "recent_errors": errors}