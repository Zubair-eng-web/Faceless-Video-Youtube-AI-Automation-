import sqlite3
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core import db
from app.services import perf_intel as pi
from app.api.perf_routes import register_perf_routes


def v(i, topic, views, likes=0, comments=0, lang="English", privacy="public"):
    return {"id": i, "topic": topic, "title": topic, "language": lang, "channel_id": 1, "privacy": privacy,
            "views": views, "likes": likes, "comments": comments, "stats_at": "x" if views is not None else None}


def test_overview_totals_and_unmeasured_not_zero():
    o = pi.build_overview([v(1, "Moon", 100, 10, 5), v(2, "Mars", None), v(3, "Moon", 300, 20, 0)])
    assert o["videos"] == 3 and o["measured"] == 2 and o["views"] == 400
    assert o["engagement"] == 8.75
    assert o["by_topic"][0]["name"] == "moon" and o["by_topic"][0]["avg_views"] == 200.0
    assert o["best"]["id"] == 3
    assert "Retention" in o["unavailable"]


def test_notes_for_private_and_no_stats():
    o = pi.build_overview([v(1, "A", None, privacy="private")])
    assert o["measured"] == 0 and len(o["notes"]) == 2 and o["engagement"] is None


def test_empty():
    o = pi.build_overview([])
    assert o["videos"] == 0 and o["best"] is None and o["by_topic"] == []


def test_zero_views_engagement_none():
    assert pi.build_overview([v(1, "A", 0, 5, 5)])["rows"][0]["engagement"] is None


def test_compare():
    c = pi.compare(v(1, "A", 100, 10, 0), v(2, "B", 250, 10, 0))
    assert c["diff_b_minus_a"]["views"] == 150 and c["complete"]
    c2 = pi.compare(v(1, "A", None), v(2, "B", 5))
    assert c2["diff_b_minus_a"]["views"] is None and not c2["complete"]


def test_routes(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    ids = [db.create_job(p, None, t, "English") for t in ("Moon", "Mars")]
    con = sqlite3.connect(p)
    con.execute("UPDATE videos SET status='published', views=100, likes=5, comments=1")
    con.commit()
    con.close()
    app = FastAPI()
    register_perf_routes(app, p)
    c = TestClient(app)
    r = c.get("/performance").json()
    assert r["videos"] == 2 and r["views"] == 200
    assert c.get(f"/performance/compare?a={ids[0]}&b={ids[1]}").status_code == 200
    assert c.get("/performance/compare?a=1&b=999").status_code == 404