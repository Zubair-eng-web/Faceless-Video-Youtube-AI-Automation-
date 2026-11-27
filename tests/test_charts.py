from datetime import date

from dashboard.charts import daily_counts, kind_counts, status_counts

V = [{"created_at": "2026-11-09T10:00:00", "status": "ready", "duration": 40},
     {"created_at": "2026-11-09T12:00:00", "status": "published", "duration": 590},
     {"created_at": "2026-11-07T08:00:00", "status": "ready", "duration": None},
     {"created_at": "bad", "status": "failed", "duration": 30}]


def test_daily_counts_window_and_bad_dates():
    d = daily_counts(V, 3, today=date(2026, 11, 9))
    assert d == [("2026-11-07", 1), ("2026-11-08", 0), ("2026-11-09", 2)]
    assert len(daily_counts([], 30, today=date(2026, 11, 9))) == 30


def test_status_and_kind():
    assert status_counts(V) == {"ready": 2, "published": 1, "failed": 1}
    assert kind_counts(V) == {"Short": 3, "Long": 1}
