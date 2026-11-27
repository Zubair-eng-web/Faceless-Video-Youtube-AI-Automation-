import threading

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.multi_routes import register_multi_routes
from app.core import db
from app.services import multitopic as mt
from app.services import multitopic_ai as ai
from app.services import multitopic_state as ms


def make_app(tmp_path, calls):
    path = tmp_path / "t.db"
    db.init_db(path)

    def runner(run_dir, voice=None, transition=0.4):
        calls.append(run_dir)
        raise RuntimeError("fake render fail")

    app = FastAPI()
    register_multi_routes(app, path, runner=runner, lock=threading.Lock(), output_dir=tmp_path / "out",
                          client_factory=lambda: None)
    return app, path


def approved():
    s = ms.new_state(mt.build_plan("Space", ["Moon", "Mars"], 10), "English")
    s = ms.set_outline(s, ai.MultiOutline(title="T", hook="H", topics=[
        ai.OutlineTopic(title="Moon", summary="s", key_points=["a"]),
        ai.OutlineTopic(title="Mars", summary="s", key_points=["b"])]))
    return ms.approve(s)


def test_start_blocked_when_not_approved(tmp_path):
    app, path = make_app(tmp_path, [])
    c = TestClient(app)
    s = approved()
    s["approved"] = False
    assert c.post("/multi/start", json={"state": s}).status_code == 409
    s2 = approved()
    s2["outline"]["hook"] = "changed after approval"
    assert c.post("/multi/start", json={"state": s2}).status_code == 409
    assert db.list_videos(path, None, None, 10) == []


def test_plan_rejects_bad_duration(tmp_path):
    app, _ = make_app(tmp_path, [])
    r = TestClient(app).post("/multi/plan", json={"main_topic": "x", "topics": ["a"], "minutes": 7, "smart": False})
    assert r.status_code == 422


def test_plan_without_ai(tmp_path):
    app, _ = make_app(tmp_path, [])
    r = TestClient(app).post("/multi/plan", json={"main_topic": "Space", "topics": ["a", "b", "c"],
                                                  "minutes": 15, "smart": False})
    assert r.status_code == 200
    assert sum(t["seconds"] for t in r.json()["topics"]) == 900


def test_start_then_fail_then_resume(tmp_path):
    calls = []
    app, path = make_app(tmp_path, calls)
    c = TestClient(app)
    r = c.post("/multi/start", json={"state": approved()})
    assert r.status_code == 202
    vid = r.json()["id"]
    d = c.get(f"/videos/{vid}/multi").json()
    assert d["status"] == "failed" and "fake render fail" in d["error"]
    assert [t["title"] for t in d["topics"]] == ["Moon", "Mars"]
    assert c.post(f"/videos/{vid}/multi/resume").status_code == 202
    assert len(calls) == 2
    assert c.get("/videos/9999/multi").status_code == 404