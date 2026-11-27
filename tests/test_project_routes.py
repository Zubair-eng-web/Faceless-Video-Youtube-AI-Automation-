import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.project_routes import register_project_routes
from app.core import db


@pytest.fixture
def env(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    app = FastAPI()
    register_project_routes(app, p)
    return TestClient(app), p


def test_draft_lifecycle(env):
    c, _ = env
    r = c.post("/projects/drafts", json={"topic": "Black holes", "kind": "long", "minutes": 12})
    assert r.status_code == 200 and r.json()["ref"] == "d1"
    assert c.get("/projects").json()[0]["bucket"] == "draft"
    assert c.post("/projects/d1/rename", json={"title": "BH"}).json() == {"title": "BH"}
    assert c.post("/projects/d1/duplicate").json()["ref"] == "d2"
    assert c.delete("/projects/drafts/1").json()["deleted"] is True
    assert len(c.get("/projects").json()) == 1


def test_errors(env):
    c, p = env
    assert c.post("/projects/drafts", json={"topic": "x"}).status_code == 400
    assert c.post("/projects/v99/rename", json={"title": "a"}).status_code == 404
    assert c.post("/projects/zz/rename", json={"title": "a"}).status_code == 400
    assert c.delete("/projects/drafts/77").status_code == 404


def test_video_rename_and_filter(env):
    c, p = env
    db.create_job(p, None, "Moon facts", "English")
    c.post("/projects/v1/rename", json={"title": "Moon special"})
    rows = c.get("/projects", params={"q": "special", "bucket": "processing"}).json()
    assert [r["title"] for r in rows] == ["Moon special"]