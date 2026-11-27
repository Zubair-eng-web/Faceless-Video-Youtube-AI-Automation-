import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.project_routes import register_project_routes
from app.core import db
from app.services import jobcontrol as jc


@pytest.fixture
def env(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    app = FastAPI()
    register_project_routes(app, p)  # job routes khud judte hain
    yield TestClient(app), p
    jc.clear_cancel(1)


def test_status_route(env):
    c, _ = env
    r = c.get("/jobs/status")
    assert r.status_code == 200 and "disk_free_gb" in r.json()


def test_cancel_queued(env):
    c, p = env
    vid = db.create_job(p, None, "Moon", "English")
    r = c.post(f"/jobs/{vid}/cancel")
    assert r.json()["cancelled"] is True
    assert db.get_video(p, vid)["status"] == "failed"
    assert jc.is_cancelled(vid)


def test_cancel_generating_only_requests(env):
    c, p = env
    vid = db.create_job(p, None, "Moon", "English")
    db.transition(p, vid, "generating", {"queued"})
    r = c.post(f"/jobs/{vid}/cancel").json()
    assert r["requested"] is True and r["cancelled"] is False
    assert db.get_video(p, vid)["status"] == "generating"


def test_cancel_errors(env):
    c, p = env
    assert c.post("/jobs/99/cancel").status_code == 404
    vid = db.create_job(p, None, "Moon", "English")
    db.transition(p, vid, "ready", {"queued"})
    assert c.post(f"/jobs/{vid}/cancel").status_code == 409


def test_cleanup_dry_run(env, monkeypatch, tmp_path):
    c, _ = env
    monkeypatch.setattr(jc, "default_roots", lambda: [tmp_path])
    r = c.post("/jobs/cleanup", params={"dry_run": "true"})
    assert r.status_code == 200 and r.json()["dry_run"] is True