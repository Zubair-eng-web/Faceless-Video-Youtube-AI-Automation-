"""Step 115i: Multi-Topic React page aur /multi/edit route."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.multi_routes import register_multi_routes

FE = Path(__file__).resolve().parent.parent / "frontend" / "src"


def read(rel):
    return (FE / rel).read_text(encoding="utf-8")


def make_client(tmp_path):
    app = FastAPI()
    register_multi_routes(app, str(tmp_path / "t.db"), runner=lambda **kw: {}, output_dir=str(tmp_path))
    return TestClient(app)


def plan(client):
    r = client.post("/multi/plan", json={"main_topic": "Space", "topics": ["Moon", "Mars", "Sun"],
                                         "minutes": 10, "smart": False})
    assert r.status_code == 200
    return r.json()


def test_page_uses_all_multi_endpoints():
    src = read("pages/Multi.jsx")
    for p in ["/multi/suggest", "/multi/plan", "/multi/outline", "/multi/edit", "/multi/start", "/multi/resume"]:
        assert p in src


def test_app_has_multi_route():
    app = read("App.jsx")
    assert 'import Multi from "./pages/Multi.jsx"' in app
    assert 'id: "multi"' in app


def test_edit_changes_durations(tmp_path):
    c = make_client(tmp_path)
    s = plan(c)
    titles = [t["title"] for t in s["topics"]]
    r = c.post("/multi/edit", json={"state": s, "topics": titles, "durations": [180, 200, 220]})
    assert r.status_code == 200
    body = r.json()
    assert [t["seconds"] for t in body["state"]["topics"]] == [180, 200, 220]
    assert body["approved"] is False


def test_edit_rejects_wrong_total(tmp_path):
    c = make_client(tmp_path)
    s = plan(c)
    titles = [t["title"] for t in s["topics"]]
    r = c.post("/multi/edit", json={"state": s, "topics": titles, "durations": [100, 100, 100]})
    assert r.status_code == 422


def test_cannot_approve_without_outline(tmp_path):
    c = make_client(tmp_path)
    r = c.post("/multi/edit", json={"state": plan(c), "approve": True})
    assert r.status_code == 422