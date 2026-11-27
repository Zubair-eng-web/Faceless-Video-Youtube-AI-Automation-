from datetime import datetime

import pytest

from app.core import db_production as dbp
from app.services import production as prod


def test_normalize_multi_time():
    assert dbp.normalize_time("19:00, 9:00") == "09:00,19:00"
    assert dbp.normalize_time("9:05") == "09:05"
    for bad in ("", "25:00", "9", "09:00,xx"):
        with pytest.raises(ValueError):
            dbp.normalize_time(bad)


def _run(monkeypatch, times, daily, hhmm, produced):
    ch = {"id": 1, "niche": "space", "produce_at": times, "daily_videos": daily}
    monkeypatch.setattr(prod.db_production, "scheduled_channels", lambda p: [ch])
    monkeypatch.setattr(prod.db_production, "count_today", lambda p, c, d: (produced, 0))
    monkeypatch.setattr(prod, "run_one", lambda *a, **k: 7)
    h, m = map(int, hhmm.split(":"))
    return prod.produce_due("x", None, now=lambda: datetime(2026, 11, 10, h, m))


def test_two_times_one_video_each(monkeypatch):
    assert _run(monkeypatch, "09:00,19:00", 2, "08:00", 0) == []
    assert _run(monkeypatch, "09:00,19:00", 2, "09:30", 0) == [7]
    assert _run(monkeypatch, "09:00,19:00", 2, "10:00", 1) == []      # sham ka intezar
    assert _run(monkeypatch, "09:00,19:00", 2, "19:30", 1) == [7]
    assert _run(monkeypatch, "09:00,19:00", 2, "20:00", 2) == []


def test_single_time_keeps_old_behaviour(monkeypatch):
    assert _run(monkeypatch, "09:00", 3, "09:30", 2) == [7]
    assert _run(monkeypatch, "09:00", 3, "09:30", 3) == []
