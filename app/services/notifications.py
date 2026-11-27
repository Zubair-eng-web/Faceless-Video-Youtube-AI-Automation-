"""Notification Center: videos ki halat se notifications banana aur store karna (table CREATE IF NOT EXISTS)."""
import sqlite3
from datetime import datetime, timezone

from app.core import db

LEVELS = ("error", "warning", "info")

_SCHEMA = """CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    level TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    link TEXT NOT NULL DEFAULT '',
    dedupe_key TEXT UNIQUE,
    is_read INTEGER NOT NULL DEFAULT 0
)"""


def _con(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute(_SCHEMA)
    return con


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def add(path, level, title, message="", source="", link="", key=None):
    """Nayi notification. Wahi key dobara aaye to nahi banti. True agar nayi bani."""
    if level not in LEVELS:
        level = "info"
    con = _con(path)
    try:
        cur = con.execute(
            "INSERT OR IGNORE INTO notifications (created_at, level, title, message, source, link, dedupe_key)"
            " VALUES (?,?,?,?,?,?,?)",
            (_now(), level, str(title)[:200], str(message or "")[:600], source, link, key))
        con.commit()
        return cur.rowcount == 1
    finally:
        con.close()


def list_items(path, unread_only=False, limit=100):
    con = _con(path)
    try:
        sql = "SELECT * FROM notifications" + (" WHERE is_read=0" if unread_only else "")
        rows = con.execute(sql + " ORDER BY id DESC LIMIT ?", (max(1, min(int(limit), 500)),)).fetchall()
        return [{**dict(r), "is_read": bool(r["is_read"])} for r in rows]
    finally:
        con.close()


def unread_count(path):
    con = _con(path)
    try:
        return con.execute("SELECT COUNT(*) FROM notifications WHERE is_read=0").fetchone()[0]
    finally:
        con.close()


def mark_read(path, nid):
    con = _con(path)
    try:
        cur = con.execute("UPDATE notifications SET is_read=1 WHERE id=?", (nid,))
        con.commit()
        return cur.rowcount == 1
    finally:
        con.close()


def mark_all_read(path):
    con = _con(path)
    try:
        cur = con.execute("UPDATE notifications SET is_read=1 WHERE is_read=0")
        con.commit()
        return cur.rowcount
    finally:
        con.close()


def clear_read(path):
    con = _con(path)
    try:
        cur = con.execute("DELETE FROM notifications WHERE is_read=1")
        con.commit()
        return cur.rowcount
    finally:
        con.close()


def _videos(path, status):
    try:
        return db.list_videos(path, status, None, 50)
    except Exception:  # noqa: BLE001
        return []


def sync_from_videos(path):
    """Videos ki maujooda halat se notifications banata hai (sirf padhta hai). Nayi ginti wapas."""
    made = 0
    for v in _videos(path, "failed"):
        name = v["title"] or v["topic"] or ("Video #%s" % v["id"])
        made += add(path, "error", "Video failed: " + name, v["error"] or "", "video",
                    "#/production", "failed:%s:%s" % (v["id"], v["updated_at"]))
    for v in _videos(path, "publish_failed"):
        name = v["title"] or v["topic"] or ("Video #%s" % v["id"])
        made += add(path, "error", "Publish failed: " + name, v["publish_error"] or "", "publish",
                    "#/calendar", "publish_failed:%s:%s" % (v["id"], v["updated_at"]))
    for status in ("needs_review", "ready"):
        for v in _videos(path, status):
            name = v["title"] or v["topic"] or ("Video #%s" % v["id"])
            level = "warning" if status == "needs_review" else "info"
            text = "Needs review: " if status == "needs_review" else "Ready for approval: "
            made += add(path, level, text + name, "", "approval", "#/approvals",
                        "%s:%s" % (status, v["id"]))
    return made