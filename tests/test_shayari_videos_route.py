import threading

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.shayari_routes import register_shayari_routes
from app.core import db
from app.services import shayari_core as core


def make(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    app = FastAPI()
    register_shayari_routes(app, path, runner=lambda **kw: None)
    return path, TestClient(app)


def test_lists_only_shayari_videos(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "enabled", lambda: True)
    path, c = make(tmp_path)
    sh = tmp_path / "run_sh"
    sh.mkdir()
    (sh / core.POEM_FILE).write_text("{}", encoding="utf-8")
    other = tmp_path / "run_other"
    other.mkdir()
    a = db.create_job(path, None, "poem", "Urdu")
    db.set_run_dir(path, a, str(sh))
    b = db.create_job(path, None, "plain", "English")
    db.set_run_dir(path, b, str(other))
    db.create_job(path, None, "norun", "English")
    r = c.get("/shayari/videos")
    assert r.status_code == 200
    assert [v["id"] for v in r.json()] == [a]


def test_disabled_gives_403(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "enabled", lambda: False)
    _, c = make(tmp_path)
    assert c.get("/shayari/videos").status_code == 403