from datetime import datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.performance_routes import register_performance_routes
from app.core import db
from app.services import performance as perf

NOW = datetime(2026, 11, 27, 12, 0, 0)


def make(p, topic, lang, dur, views, likes, comments, pub):
    vid = db.create_job(p, None, topic, lang)
    with db.connect(p) as con:
        con.execute("UPDATE videos SET status='published', title=?, duration=?, published_at=?, views=?, "
                    "likes=?, comments=? WHERE id=?", (topic, dur, pub, views, likes, comments, vid))
    return vid


def seed(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    make(p, "Mars dust storms", "English", 40, 1000, 80, 20, "2026-11-20T09:00:00")
    make(p, "Mars red planet", "English", 45, 800, 40, 10, "2026-11-21T09:00:00")
    make(p, "Moon facts", "Urdu", 50, 100, 1, 0, "2026-11-22T18:00:00")
    make(p, "Moon dust story", "Urdu", 600, 50, 0, 0, "2026-11-23T18:00:00")
    return p


def test_metrics_and_format():
    v = {"id": 1, "title": "T", "duration": 600, "views": 100, "likes": 5, "comments": 5,
         "published_at": "2026-11-17T12:00:00"}
    m = perf.video_metrics(v, NOW)
    assert m["format"] == "long" and m["engagement"] == 0.1 and m["views_per_day"] == 10.0 and m["hour"] == 12


def test_report_groups_scores_insights(tmp_path):
    p = seed(tmp_path)
    r = perf.build_report(p, now=NOW)
    assert r["summary"]["videos"] == 4
    scores = [v["score"] for v in r["videos"]]
    assert max(scores) == 100 and min(scores) == 0
    assert r["by_language"][0]["key"] == "English"
    assert {g["key"] for g in r["by_format"]} == {"short", "long"}
    assert any(w["word"] == "mars" for w in r["title_words"])
    assert any("English" in t for t in r["insights"])


def test_zero_views_note(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    make(p, "A topic", "English", 40, 0, 0, 0, "2026-11-20T09:00:00")
    assert "0" in perf.build_report(p, now=NOW)["insights"][0]


def test_empty_report(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    r = perf.build_report(p, now=NOW)
    assert r["videos"] == [] and r["summary"]["videos"] == 0


def test_routes(tmp_path):
    p = seed(tmp_path)
    app = FastAPI()
    register_performance_routes(app, p)
    c = TestClient(app)
    assert len(c.get("/performance").json()["videos"]) == 4
    r = c.get("/performance/compare", params={"a": 1, "b": 3}).json()
    assert r["diff_a_minus_b"]["views"] == 900
    assert c.get("/performance/compare", params={"a": 1, "b": 99}).status_code == 404
