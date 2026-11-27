"""My Projects: videos aur drafts ek hi list mein; rename, duplicate, search, filter.
Naye tables CREATE IF NOT EXISTS se banti hain (purani migrations nahi chhedi)."""
from pathlib import Path

from app.core import db
from app.core.context import scoped_user_id

SCHEMA = """
CREATE TABLE IF NOT EXISTS project_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, title TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'short', topic TEXT NOT NULL DEFAULT '', language TEXT NOT NULL DEFAULT 'English',
    seconds INTEGER NOT NULL DEFAULT 40, minutes REAL NOT NULL DEFAULT 10, channel_id INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_names (
    video_id INTEGER PRIMARY KEY, title TEXT NOT NULL, updated_at TEXT NOT NULL
);
"""
PROCESSING = {"queued", "generating", "publishing"}
FAILED = {"failed", "publish_failed", "rejected"}
KINDS = ("short", "long")


def ensure(path) -> None:
    with db.connect(path) as con:
        con.executescript(SCHEMA)


def bucket_of(status: str) -> str:
    if status == "draft":
        return "draft"
    if status in PROCESSING:
        return "processing"
    if status in FAILED:
        return "failed"
    return "completed"


def kind_of_video(v: dict) -> str:
    """short / long / multi. Run folder ki files se andaza, warna duration (90s se zyada = long)."""
    rd = v.get("run_dir")
    if rd:
        try:
            p = Path(rd)
            if (p / "multi_state.json").exists():
                return "multi"
            if any(p.glob("long_*.json")):
                return "long"
        except OSError:
            pass
    return "long" if (v.get("duration") or 0) > 90 else "short"


def _title(s: str) -> str:
    return " ".join((s or "").split())[:120]


def _split_ref(ref: str):
    if not ref or ref[0] not in "vd" or not ref[1:].isdigit():
        raise ValueError("Galat project ref")
    return ref[0], int(ref[1:])


def _draft_row(d) -> dict:
    d = dict(d)
    return {"ref": f"d{d['id']}", "id": d["id"], "type": "draft", "title": d["title"] or d["topic"],
            "topic": d["topic"], "language": d["language"], "status": "draft", "bucket": "draft",
            "kind": d["kind"], "duration": None, "seconds": d["seconds"], "minutes": d["minutes"],
            "channel_id": d["channel_id"], "created_at": d["created_at"], "error": None}


def list_projects(path, q: str = "", bucket: str = "", kind: str = "", limit: int = 500) -> list[dict]:
    ensure(path)
    uid = scoped_user_id()
    with db.connect(path) as con:
        names = {r["video_id"]: r["title"] for r in con.execute("SELECT video_id, title FROM project_names")}
        if uid is None:
            drafts = con.execute("SELECT * FROM project_drafts").fetchall()
        else:
            drafts = con.execute("SELECT * FROM project_drafts WHERE user_id = ?", (uid,)).fetchall()
    rows = []
    for v in db.list_videos(path, limit=limit):
        rows.append({"ref": f"v{v['id']}", "id": v["id"], "type": "video",
                     "title": names.get(v["id"]) or v.get("title") or v.get("topic") or f"Video #{v['id']}",
                     "topic": v.get("topic") or "", "language": v.get("language") or "",
                     "status": v["status"], "bucket": bucket_of(v["status"]), "kind": kind_of_video(v),
                     "duration": v.get("duration"), "seconds": None, "minutes": None,
                     "channel_id": v.get("channel_id"), "created_at": v.get("created_at"),
                     "error": v.get("error")})
    rows += [_draft_row(d) for d in drafts]
    needle = (q or "").strip().lower()
    out = []
    for r in rows:
        hay = " ".join([r["title"], r["topic"], r["language"]]).lower()
        if needle and needle not in hay:
            continue
        if bucket and r["bucket"] != bucket:
            continue
        if kind and r["kind"] != kind:
            continue
        out.append(r)
    out.sort(key=lambda r: r["created_at"] or "", reverse=True)
    return out


def get_draft(path, draft_id: int) -> dict:
    ensure(path)
    with db.connect(path) as con:
        row = con.execute("SELECT * FROM project_drafts WHERE id = ?", (draft_id,)).fetchone()
    uid = scoped_user_id()
    if row is None or (uid is not None and row["user_id"] != uid):
        raise db.NotFoundError(f"Draft {draft_id} nahi mila")
    return dict(row)


def create_draft(path, title: str, kind: str, topic: str, language: str = "English",
                 seconds: int = 40, minutes: float = 10.0, channel_id=None) -> dict:
    ensure(path)
    topic = _title(topic)
    if len(topic) < 3:
        raise ValueError("Topic kam az kam 3 harf ka likhein")
    if kind not in KINDS:
        raise ValueError("Type short ya long hona chahiye")
    seconds = max(15, min(90, int(seconds)))
    minutes = max(3.0, min(20.0, float(minutes)))
    with db.connect(path) as con:
        cur = con.execute(
            "INSERT INTO project_drafts (user_id, title, kind, topic, language, seconds, minutes, channel_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (scoped_user_id(), _title(title) or topic[:60], kind, topic, language or "English",
             seconds, minutes, channel_id, db._now()))
        row = con.execute("SELECT * FROM project_drafts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _draft_row(row)


def delete_draft(path, draft_id: int) -> None:
    get_draft(path, draft_id)  # maujoodgi aur owner check
    with db.connect(path) as con:
        con.execute("DELETE FROM project_drafts WHERE id = ?", (draft_id,))


def rename(path, ref: str, title: str) -> str:
    ensure(path)
    title = _title(title)
    if not title:
        raise ValueError("Naam khali nahi ho sakta")
    typ, num = _split_ref(ref)
    if typ == "v":
        if db.get_video(path, num) is None:
            raise db.NotFoundError(f"Video {num} nahi mili")
        with db.connect(path) as con:
            con.execute("INSERT INTO project_names (video_id, title, updated_at) VALUES (?, ?, ?) "
                        "ON CONFLICT(video_id) DO UPDATE SET title = excluded.title, updated_at = excluded.updated_at",
                        (num, title, db._now()))
    else:
        get_draft(path, num)
        with db.connect(path) as con:
            con.execute("UPDATE project_drafts SET title = ? WHERE id = ?", (title, num))
    return title


def duplicate(path, ref: str) -> dict:
    """Video ya draft se naya draft (video dobara nahi banti, sirf idea copy hota hai)."""
    ensure(path)
    typ, num = _split_ref(ref)
    if typ == "d":
        d = get_draft(path, num)
        return create_draft(path, f"{d['title']} (copy)", d["kind"], d["topic"], d["language"],
                            d["seconds"], d["minutes"], d["channel_id"])
    v = db.get_video(path, num)
    if v is None:
        raise db.NotFoundError(f"Video {num} nahi mili")
    if not (v.get("topic") or "").strip():
        raise ValueError("Is video ka topic nahi, duplicate nahi ho sakta")
    kind = "long" if kind_of_video(v) in ("long", "multi") else "short"
    dur = float(v.get("duration") or 0)
    seconds = round(dur) if kind == "short" and dur else 40
    minutes = dur / 60 if kind == "long" and dur else 10.0
    names = {}
    with db.connect(path) as con:
        row = con.execute("SELECT title FROM project_names WHERE video_id = ?", (num,)).fetchone()
    base = (row["title"] if row else None) or v.get("title") or v["topic"]
    return create_draft(path, f"{base} (copy)", kind, v["topic"], v.get("language") or "English",
                        seconds, minutes, v.get("channel_id"))