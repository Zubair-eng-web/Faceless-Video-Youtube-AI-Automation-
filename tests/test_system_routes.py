from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import system_routes as sr
from app.core import db


def make(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    app = FastAPI()
    sr.register_system_routes(app, path)
    return path, TestClient(app)


def test_shape_and_database_ok(tmp_path):
    _, c = make(tmp_path)
    d = c.get("/system/health").json()
    for k in ("ffmpeg", "ffprobe", "database", "telegram", "jobs", "recent_errors"):
        assert k in d
    assert d["database"]["ok"] is True


def test_missing_ffmpeg_reported(tmp_path, monkeypatch):
    _, c = make(tmp_path)
    monkeypatch.setattr(sr.shutil, "which", lambda name: None)
    d = c.get("/system/health").json()
    assert d["ffmpeg"]["ok"] is False and d["ffprobe"]["ok"] is False


def test_recent_errors_listed(tmp_path):
    path, c = make(tmp_path)
    vid = db.create_job(path, None, "topic", "English")
    db.fail_video(path, vid, "boom")
    errs = c.get("/system/health").json()["recent_errors"]
    assert errs and errs[0]["error"] == "boom"


def test_main_registers_system_route():
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert "register_system_routes" in src