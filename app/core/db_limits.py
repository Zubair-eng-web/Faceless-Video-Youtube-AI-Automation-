"""Per-user limits: roz ki videos aur Gemini requests."""
from datetime import date

from app.api.auth import load_env
from app.core.db import _now, connect


def _int_env(name, default):
    try:
        return max(0, int(load_env(name) or default))
    except ValueError:
        return default


def default_limits() -> dict:
    return {"daily_videos": _int_env("USER_DAILY_VIDEOS", 5),
            "daily_gemini": _int_env("USER_DAILY_GEMINI", 200)}


def get_limits(db_path, user_id) -> dict:
    with connect(db_path) as con:
        row = con.execute("SELECT daily_videos, daily_gemini FROM user_limits WHERE user_id = ?",
                          (user_id,)).fetchone()
    if row:
        return {"daily_videos": row["daily_videos"], "daily_gemini": row["daily_gemini"], "custom": True}
    return {**default_limits(), "custom": False}


def set_limits(db_path, user_id, daily_videos: int, daily_gemini: int) -> dict:
    if daily_videos < 0 or daily_gemini < 0:
        raise ValueError("Limit 0 ya us se zyada honi chahiye")
    with connect(db_path) as con:
        con.execute(
            "INSERT INTO user_limits (user_id, daily_videos, daily_gemini, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET daily_videos = excluded.daily_videos, "
            "daily_gemini = excluded.daily_gemini, updated_at = excluded.updated_at",
            (user_id, daily_videos, daily_gemini, _now()),
        )
    return get_limits(db_path, user_id)


def _day(day):
    return day or date.today().isoformat()


def videos_today(db_path, user_id, day=None) -> int:
    with connect(db_path) as con:
        return con.execute(
            "SELECT COUNT(*) FROM videos WHERE user_id = ? AND created_at LIKE ? AND status != 'failed'",
            (user_id, _day(day) + "%"),
        ).fetchone()[0]


def is_unlimited(user) -> bool:
    return not user or user.get("role") == "admin" or user.get("id") == "service"


def check_video_quota(db_path, user) -> dict:
    if is_unlimited(user):
        return {"ok": True, "used": 0, "limit": None}
    used = videos_today(db_path, user["id"])
    limit = get_limits(db_path, user["id"])["daily_videos"]
    return {"ok": used < limit, "used": used, "limit": limit}


def user_can_produce(db_path, user_id) -> bool:
    """Scheduler ke liye: user_id None (admin ka purana data) hamesha allowed."""
    if user_id is None:
        return True
    with connect(db_path) as con:
        row = con.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
    if row and row["role"] == "admin":
        return True
    return videos_today(db_path, user_id) < get_limits(db_path, user_id)["daily_videos"]


def add_gemini(db_path, user_id, n: int = 1) -> None:
    if user_id is None:
        return
    with connect(db_path) as con:
        con.execute(
            "INSERT INTO gemini_usage (user_id, day, requests) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, day) DO UPDATE SET requests = requests + excluded.requests",
            (user_id, _day(None), n),
        )


def gemini_today(db_path, user_id, day=None) -> int:
    with connect(db_path) as con:
        row = con.execute("SELECT requests FROM gemini_usage WHERE user_id = ? AND day = ?",
                          (user_id, _day(day))).fetchone()
    return row["requests"] if row else 0


class GeminiLimitError(RuntimeError):
    pass


def consume_gemini(db_path, user, n: int = 1) -> None:
    """Gemini request se pehle: limit poori ho to error, warna ginti badhao. Admin/service unlimited."""
    if is_unlimited(user):
        return
    uid = user["id"]
    limit = get_limits(db_path, uid)["daily_gemini"]
    used = gemini_today(db_path, uid)
    if used + n > limit:
        raise GeminiLimitError(f"Aaj ki Gemini limit khatam ({used}/{limit}). Kal dobara koshish karein.")
    add_gemini(db_path, uid, n)
