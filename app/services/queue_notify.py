"""Queue ke failed jobs ko Notification Center mein dikhana (dedupe key mein updated_at, retry ke baad dobara bhi)."""
import sqlite3

from app.services import notifications as nf


def sync_queue(path) -> int:
    made = 0
    try:
        con = sqlite3.connect(str(path))
        con.row_factory = sqlite3.Row
        try:
            rows = con.execute("SELECT id, kind, topic, error, updated_at FROM queue_jobs "
                               "WHERE status='failed' ORDER BY id DESC LIMIT 50").fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return 0
    for r in rows:
        name = r["topic"] or r["kind"]
        made += nf.add(path, "error", "Queue job failed: " + str(name), r["error"] or "", "queue", "#/queue",
                       "queue_failed:%s:%s" % (r["id"], r["updated_at"]))
    return made


def sync_all(path) -> int:
    return nf.sync_from_videos(path) + sync_queue(path)