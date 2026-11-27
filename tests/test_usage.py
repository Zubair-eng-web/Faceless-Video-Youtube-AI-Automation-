import sqlite3
from datetime import date

from fastapi import FastAPI

from app.api.usage_routes import register_usage_routes
from app.services import usage as u

TODAY = date(2026, 11, 19)


def make_db(tmp_path, with_gemini=True):
    p = tmp_path / "u.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE videos (id INTEGER PRIMARY KEY, published_at TEXT)")
    if with_gemini:
        con.execute("CREATE TABLE gemini_usage (user_id TEXT, day TEXT, requests INTEGER)")
        con.executemany("INSERT INTO gemini_usage VALUES (?, ?, ?)",
                        [("a", "2026-11-19", 5), ("b", "2026-11-19", 3), ("a", "2026-11-17", 4)])
    con.executemany("INSERT INTO videos VALUES (?, ?)",
                    [(1, "2026-11-19T08:00:00"), (2, "2026-11-19T09:00:00"), (3, "2026-11-18T09:00:00"), (4, None)])
    con.commit()
    con.close()
    return p


def test_gemini_days(tmp_path):
    days = u.gemini_days(make_db(tmp_path), 7, TODAY)
    assert len(days) == 7 and days[-1] == {"day": "2026-11-19", "requests": 8}
    assert days[-3]["requests"] == 4 and days[0]["requests"] == 0


def test_uploads_today(tmp_path):
    assert u.uploads_today(make_db(tmp_path), TODAY) == 2


def test_summary_units(tmp_path):
    s = u.usage_summary(make_db(tmp_path), TODAY)
    assert s["youtube_units_estimate"] == 3200
    assert s["youtube_uploads_left_estimate"] == 4
    assert s["gemini_today"] == 8


def test_missing_gemini_table(tmp_path):
    s = u.usage_summary(make_db(tmp_path, with_gemini=False), TODAY)
    assert s["gemini_today"] == 0 and len(s["gemini_days"]) == 7


def test_route_registered(tmp_path):
    app = FastAPI()
    register_usage_routes(app, tmp_path / "x.db")
    assert "/usage" in {r.path for r in app.routes}