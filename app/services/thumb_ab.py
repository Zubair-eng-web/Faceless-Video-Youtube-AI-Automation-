"""Thumbnail A/B: 2-3 variants baari baari YouTube par lagana aur views/din se muqabla.
YouTube mein native A/B nahi hai aur CTR ke liye Analytics scope chahiye, is liye views/din (ishara, saboot nahi)."""
import sqlite3
import subprocess
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image

from app.services import youtube as yt
from app.services.thumbnail import extract_frame, make_thumbnail

ROTATE_HOURS = 48
MIN_HOURS = 24
MIN_GAIN = 0.10          # winner doosre se kam az kam 10% behtar ho
FRAME_POINTS = (0.25, 0.60)

SCHEMA = """
CREATE TABLE IF NOT EXISTS thumb_variants (
  id INTEGER PRIMARY KEY AUTOINCREMENT, video_id INTEGER NOT NULL, label TEXT NOT NULL,
  path TEXT NOT NULL, frame_at REAL, text TEXT, UNIQUE(video_id, label));
CREATE TABLE IF NOT EXISTS thumb_windows (
  id INTEGER PRIMARY KEY AUTOINCREMENT, video_id INTEGER NOT NULL, variant_id INTEGER NOT NULL,
  started_at TEXT NOT NULL, ended_at TEXT, views_start INTEGER NOT NULL, views_end INTEGER);
CREATE TABLE IF NOT EXISTS thumb_ab_state (
  video_id INTEGER PRIMARY KEY, status TEXT NOT NULL, winner_variant_id INTEGER);
"""


class ThumbABError(RuntimeError):
    pass


@contextmanager
def _con(db_path):
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def probe_duration(video_path, runner=subprocess.run) -> float:
    try:
        r = runner(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                    "default=nw=1:nk=1", str(video_path)], capture_output=True, text=True)
        return float(r.stdout.strip())
    except (OSError, ValueError):
        return 30.0


def list_variants(db_path, video_id) -> list[dict]:
    with _con(db_path) as con:
        return [dict(r) for r in con.execute(
            "SELECT * FROM thumb_variants WHERE video_id=? ORDER BY id", (video_id,))]


def create_variants(db_path, video_id, base_thumb, video_path, texts, out_dir, duration=None,
                    font_path=None, frame_fn=extract_frame, thumb_fn=make_thumbnail) -> list[dict]:
    """A = maujooda thumbnail (pehle se YouTube par). B aur C = alag frame aur alag text."""
    existing = list_variants(db_path, video_id)
    if existing:
        return existing
    base = Path(base_thumb)
    if not base.exists():
        raise ThumbABError("Asli thumbnail file nahi mili")
    size = Image.open(base).size
    duration = duration or probe_duration(video_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = [("A", str(base), None, None)]
    for label, text, point in zip("BC", texts, FRAME_POINTS):
        at = round(duration * point, 2)
        frame = frame_fn(video_path, at, out_dir / f"ab_frame_{label}.jpg")
        out = thumb_fn(frame, text, out_dir / f"thumb_{label}.jpg", font_path=font_path, size=size)
        rows.append((label, str(out), at, text))
    if len(rows) < 2:
        raise ThumbABError("Kam az kam ek extra text chahiye")
    with _con(db_path) as con:
        for label, path, at, text in rows:
            con.execute("INSERT INTO thumb_variants (video_id,label,path,frame_at,text) VALUES (?,?,?,?,?)",
                        (video_id, label, path, at, text))
    return list_variants(db_path, video_id)


def _open_window(con, video_id, variant_id, now, views):
    con.execute("INSERT INTO thumb_windows (video_id,variant_id,started_at,views_start) VALUES (?,?,?,?)",
                (video_id, variant_id, now.isoformat(), int(views)))


def rotate(db_path, video_id, youtube_id, service, views_now, now=None,
           rotate_hours=ROTATE_HOURS, set_fn=yt.set_thumbnail) -> dict:
    """Ek qadam: shuru, intezar, agla variant lagana, ya khatam. Baar baar chalana mehfooz hai."""
    now = now or datetime.now()
    with _con(db_path) as con:
        variants = con.execute("SELECT * FROM thumb_variants WHERE video_id=? ORDER BY id", (video_id,)).fetchall()
        if len(variants) < 2:
            raise ThumbABError("Pehle variants banayein (create)")
        state = con.execute("SELECT * FROM thumb_ab_state WHERE video_id=?", (video_id,)).fetchone()
        if state and state["status"] == "done":
            return {"action": "done"}
        win = con.execute("SELECT * FROM thumb_windows WHERE video_id=? AND ended_at IS NULL", (video_id,)).fetchone()
        if win is None:
            if con.execute("SELECT COUNT(*) FROM thumb_windows WHERE video_id=?", (video_id,)).fetchone()[0]:
                return {"action": "complete"}
            _open_window(con, video_id, variants[0]["id"], now, views_now)  # A pehle se lagi hui hai
            return {"action": "started", "label": variants[0]["label"]}
        started = datetime.fromisoformat(win["started_at"])
        elapsed = now - started
        if elapsed < timedelta(hours=rotate_hours):
            left = timedelta(hours=rotate_hours) - elapsed
            return {"action": "wait", "hours_left": round(left.total_seconds() / 3600, 1)}
        con.execute("UPDATE thumb_windows SET ended_at=?, views_end=? WHERE id=?",
                    (now.isoformat(), int(views_now), win["id"]))
        ids = [v["id"] for v in variants]
        idx = ids.index(win["variant_id"])
        if idx + 1 >= len(variants):
            con.execute("INSERT OR REPLACE INTO thumb_ab_state (video_id,status) VALUES (?, 'complete')", (video_id,))
            return {"action": "complete"}
        nxt = variants[idx + 1]
        set_fn(service, youtube_id, nxt["path"])   # fail ho to sab rollback
        _open_window(con, video_id, nxt["id"], now, views_now)
        return {"action": "rotated", "label": nxt["label"]}


def report(db_path, video_id, min_hours=MIN_HOURS) -> dict:
    with _con(db_path) as con:
        rows = con.execute(
            "SELECT v.id, v.label, w.started_at, w.ended_at, w.views_start, w.views_end "
            "FROM thumb_windows w JOIN thumb_variants v ON v.id=w.variant_id "
            "WHERE w.video_id=? AND w.ended_at IS NOT NULL ORDER BY w.id", (video_id,)).fetchall()
    items = []
    for r in rows:
        hours = (datetime.fromisoformat(r["ended_at"]) - datetime.fromisoformat(r["started_at"])).total_seconds() / 3600
        views = max(int(r["views_end"]) - int(r["views_start"]), 0)
        per_day = round(views / (hours / 24), 2) if hours > 0 else 0.0
        items.append({"variant_id": r["id"], "label": r["label"], "hours": round(hours, 1),
                      "views": views, "views_per_day": per_day, "eligible": hours >= min_hours})
    eligible = sorted([i for i in items if i["eligible"]], key=lambda i: i["views_per_day"], reverse=True)
    winner, note = None, "Kam az kam 2 variants ka poora waqt chahiye"
    if len(eligible) >= 2:
        best, second = eligible[0], eligible[1]
        if best["views_per_day"] >= second["views_per_day"] * (1 + MIN_GAIN) and best["views_per_day"] > 0:
            winner, note = best, "Ishara hai, saboot nahi: views/din ka muqabla"
        else:
            note = f"Koi saaf winner nahi (farq {int(MIN_GAIN * 100)}% se kam)"
    return {"variants": items, "winner": winner, "note": note}


def apply_winner(db_path, video_id, youtube_id, service, set_fn=yt.set_thumbnail) -> dict:
    rep = report(db_path, video_id)
    if not rep["winner"]:
        raise ThumbABError(rep["note"])
    win = rep["winner"]
    with _con(db_path) as con:
        path = con.execute("SELECT path FROM thumb_variants WHERE id=?", (win["variant_id"],)).fetchone()["path"]
        set_fn(service, youtube_id, path)
        con.execute("INSERT OR REPLACE INTO thumb_ab_state (video_id,status,winner_variant_id) VALUES (?, 'done', ?)",
                    (video_id, win["variant_id"]))
    return win
