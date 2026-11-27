import sqlite3
from datetime import datetime

from app.services import compliance as c
from app.services.youtube import build_body


def test_build_body_synthetic_flag():
    on = build_body("t", "d", [], "private", None, contains_synthetic=True)
    off = build_body("t", "d", [], "private", None)
    assert on["status"]["containsSyntheticMedia"] is True
    assert "containsSyntheticMedia" not in off["status"]


def test_env_flags(monkeypatch):
    monkeypatch.setenv("PUBLISH_MIN_GAP_MINUTES", "90")
    monkeypatch.setenv("SYNTHETIC_DISCLOSURE", "true")
    assert c.min_gap_minutes() == 90
    assert c.synthetic_disclosure() is True
    monkeypatch.setenv("PUBLISH_MIN_GAP_MINUTES", "abc")
    assert c.min_gap_minutes() == 0


def test_minutes_since_last_publish(tmp_path):
    db = tmp_path / "g.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE videos (id INTEGER PRIMARY KEY, published_at TEXT)")
    assert c.minutes_since_last_publish(db, datetime(2026, 11, 19, 11, 0)) is None
    con.execute("INSERT INTO videos VALUES (1, '2026-11-19T10:00:00')")
    con.commit()
    con.close()
    assert c.minutes_since_last_publish(db, datetime(2026, 11, 19, 11, 0)) == 60
