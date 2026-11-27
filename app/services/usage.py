"""Cost aur quota ka khulasa (Task 79): Gemini requests aur YouTube upload quota."""
import sqlite3
from datetime import date, timedelta

from app.services.compliance import env_value

UPLOAD_UNITS = 1600
YT_DAILY_QUOTA = 10000


def _int_env(name, default):
    try:
        return int(float(env_value(name, str(default))))
    except ValueError:
        return default


def gemini_days(db_path, days=7, today=None) -> list:
    today = today or date.today()
    start = (today - timedelta(days=days - 1)).isoformat()
    con = sqlite3.connect(db_path)
    try:
        rows = con.execute("SELECT day, SUM(requests) FROM gemini_usage WHERE day >= ? GROUP BY day",
                           (start,)).fetchall()
    except sqlite3.Error:
        rows = []
    finally:
        con.close()
    got = {str(d): int(n or 0) for d, n in rows}
    return [{"day": (today - timedelta(days=i)).isoformat(),
             "requests": got.get((today - timedelta(days=i)).isoformat(), 0)}
            for i in range(days - 1, -1, -1)]


def uploads_today(db_path, today=None) -> int:
    day = (today or date.today()).isoformat()
    con = sqlite3.connect(db_path)
    try:
        row = con.execute("SELECT COUNT(*) FROM videos WHERE substr(published_at, 1, 10) = ?", (day,)).fetchone()
        return int(row[0] or 0)
    except sqlite3.Error:
        return 0
    finally:
        con.close()


def usage_summary(db_path, today=None) -> dict:
    days = gemini_days(db_path, 7, today)
    up = uploads_today(db_path, today)
    used = up * UPLOAD_UNITS
    return {
        "gemini_today": days[-1]["requests"],
        "gemini_limit": _int_env("DAILY_GEMINI_LIMIT", 0),
        "gemini_days": days,
        "uploads_today": up,
        "upload_limit": _int_env("DAILY_UPLOAD_LIMIT", 5),
        "youtube_units_estimate": used,
        "youtube_units_quota": YT_DAILY_QUOTA,
        "youtube_uploads_left_estimate": max(0, (YT_DAILY_QUOTA - used) // UPLOAD_UNITS),
        "note": "YouTube units sirf uploads (1600 each) ka andaaza hain; asli quota Google Cloud Console mein dekhein.",
    }