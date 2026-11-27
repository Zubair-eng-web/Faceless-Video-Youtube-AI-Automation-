"""Smart Render Queue: lightweight SQLite job queue (queue/pause/cancel/retry/logs).
Naye jobs ke liye; purana /generate flow nahi badla. Ek waqt mein QUEUE_CONCURRENCY (default 1) job."""
import os
import sqlite3
import threading
import time
from datetime import datetime

from app.services import jobcontrol as jc

KINDS = {"short", "long", "redo", "multi"}
ACTIVE = ("queued", "paused", "running")


class DuplicateJobError(ValueError):
    pass


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _int_env(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def max_retries() -> int:
    return max(0, _int_env("QUEUE_MAX_RETRIES", 2))


def concurrency() -> int:
    return max(1, min(2, _int_env("QUEUE_CONCURRENCY", 1)))


def _connect(path):
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    return con


def init_queue(path) -> None:
    con = _connect(path)
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS queue_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, topic TEXT NOT NULL DEFAULT '',
            channel_id INTEGER, params TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'queued',
            attempts INTEGER NOT NULL DEFAULT 0, max_retries INTEGER NOT NULL DEFAULT 2,
            progress INTEGER NOT NULL DEFAULT 0, video_id INTEGER, error TEXT,
            run_after REAL NOT NULL DEFAULT 0, created_at TEXT, updated_at TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS queue_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL, ts TEXT, level TEXT, message TEXT)""")
        con.commit()
    finally:
        con.close()


def log(path, job_id, message, level="info") -> None:
    con = _connect(path)
    try:
        con.execute("INSERT INTO queue_logs (job_id, ts, level, message) VALUES (?,?,?,?)",
                    (job_id, _now(), level, str(message)[:500]))
        con.commit()
    finally:
        con.close()


def enqueue(path, kind, topic="", channel_id=None, params_json="{}") -> dict:
    if kind not in KINDS:
        raise ValueError(f"kind '{kind}' galat hai; chunein: {sorted(KINDS)}")
    con = _connect(path)
    try:
        dup = con.execute(
            "SELECT id FROM queue_jobs WHERE kind=? AND topic=? AND IFNULL(channel_id,-1)=? AND status IN (?,?,?)",
            (kind, topic.strip(), -1 if channel_id is None else channel_id, *ACTIVE)).fetchone()
        if dup:
            raise DuplicateJobError(f"Ye job pehle se queue mein hai (#{dup['id']})")
        cur = con.execute(
            "INSERT INTO queue_jobs (kind, topic, channel_id, params, max_retries, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (kind, topic.strip(), channel_id, params_json, max_retries(), _now(), _now()))
        con.commit()
        job_id = cur.lastrowid
    finally:
        con.close()
    log(path, job_id, f"Queued ({kind})")
    return get_job(path, job_id)


def get_job(path, job_id):
    con = _connect(path)
    try:
        row = con.execute("SELECT * FROM queue_jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None
    finally:
        con.close()


def list_jobs(path, status=None, limit=100) -> list:
    con = _connect(path)
    try:
        if status:
            rows = con.execute("SELECT * FROM queue_jobs WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit))
        else:
            rows = con.execute("SELECT * FROM queue_jobs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows.fetchall()]
    finally:
        con.close()


def job_logs(path, job_id, limit=200) -> list:
    con = _connect(path)
    try:
        rows = con.execute("SELECT ts, level, message FROM queue_logs WHERE job_id=? ORDER BY id DESC LIMIT ?",
                           (job_id, limit)).fetchall()
        return [dict(r) for r in reversed(rows)]
    finally:
        con.close()


def _set(path, job_id, **fields) -> None:
    fields["updated_at"] = _now()
    cols = ", ".join(f"{k}=?" for k in fields)
    con = _connect(path)
    try:
        con.execute(f"UPDATE queue_jobs SET {cols} WHERE id=?", (*fields.values(), job_id))
        con.commit()
    finally:
        con.close()


def _change(path, job_id, new, allowed):
    job = get_job(path, job_id)
    if job is None:
        raise LookupError("Job nahi mila")
    if job["status"] not in allowed:
        raise ValueError(f"Status '{job['status']}' mein ye kaam nahi ho sakta")
    _set(path, job_id, status=new)
    log(path, job_id, f"{job['status']} -> {new}")
    return get_job(path, job_id)


def pause(path, job_id):
    """Sirf queued job pause hota hai (chalti render ko safely pause nahi kar sakte)."""
    return _change(path, job_id, "paused", {"queued"})


def resume(path, job_id):
    return _change(path, job_id, "queued", {"paused"})


def retry(path, job_id):
    _set(path, job_id, attempts=0, error=None, run_after=0)
    return _change(path, job_id, "queued", {"failed", "cancelled"})


def cancel(path, job_id):
    job = get_job(path, job_id)
    if job is None:
        raise LookupError("Job nahi mila")
    if job["status"] in ("queued", "paused"):
        return _change(path, job_id, "cancelled", {"queued", "paused"})
    if job["status"] == "running":
        if job.get("video_id"):
            jc.request_cancel(job["video_id"])
        _set(path, job_id, error="cancel requested")
        log(path, job_id, "Cancel requested (running job agle checkpoint par rukegi)", "warning")
        return get_job(path, job_id)
    raise ValueError(f"Status '{job['status']}' mein cancel nahi ho sakta")


def next_job(path, now=None):
    now = time.time() if now is None else now
    con = _connect(path)
    try:
        row = con.execute("SELECT * FROM queue_jobs WHERE status='queued' AND run_after<=? ORDER BY id LIMIT 1",
                          (now,)).fetchone()
        return dict(row) if row else None
    finally:
        con.close()


def mark_stale(path) -> int:
    """Server restart par 'running' jobs wapas queued (resume ke liye)."""
    con = _connect(path)
    try:
        cur = con.execute("UPDATE queue_jobs SET status='queued', updated_at=? WHERE status='running'", (_now(),))
        con.commit()
        return cur.rowcount
    finally:
        con.close()


def process_one(path, handler, now=None) -> str:
    """Ek job chalata hai. Return: idle | blocked | done | retry | failed | cancelled."""
    job = next_job(path, now)
    if job is None:
        return "idle"
    problems = jc.problems()
    if problems:
        log(path, job["id"], "Wait: " + "; ".join(problems), "warning")
        return "blocked"
    _set(path, job["id"], status="running", attempts=job["attempts"] + 1, progress=5)
    log(path, job["id"], f"Started (attempt {job['attempts'] + 1})")
    try:
        result = handler(job) or {}
        _set(path, job["id"], status="done", progress=100, video_id=result.get("video_id") or job.get("video_id"))
        log(path, job["id"], "Done")
        return "done"
    except jc.JobCancelled as exc:
        _set(path, job["id"], status="cancelled", error=str(exc)[:300])
        log(path, job["id"], "Cancelled", "warning")
        return "cancelled"
    except Exception as exc:  # noqa: BLE001
        msg = (str(exc) or type(exc).__name__)[:300]
        recoverable = not isinstance(exc, (ValueError, jc.JobBlocked)) or isinstance(exc, jc.JobBlocked)
        attempts = job["attempts"] + 1
        if recoverable and attempts <= job["max_retries"]:
            delay = 30 * attempts
            _set(path, job["id"], status="queued", error=msg, run_after=(time.time() if now is None else now) + delay)
            log(path, job["id"], f"Failed: {msg}. Retry in {delay}s", "warning")
            return "retry"
        _set(path, job["id"], status="failed", error=msg)
        log(path, job["id"], f"Failed: {msg}", "error")
        return "failed"


class Worker(threading.Thread):
    def __init__(self, path, handler, interval=3.0):
        super().__init__(daemon=True)
        self.path, self.handler, self.interval = path, handler, interval
        self._stop_evt = threading.Event()

    def run(self):
        while not self._stop_evt.is_set():
            try:
                state = process_one(self.path, self.handler)
            except Exception:  # noqa: BLE001 - worker kabhi na mare
                state = "idle"
            self._stop_evt.wait(self.interval if state in ("idle", "blocked") else 0.5)

    def stop(self):
        self._stop_evt.set()


def summary(path) -> dict:
    out = {s: 0 for s in ("queued", "paused", "running", "done", "failed", "cancelled")}
    con = _connect(path)
    try:
        for r in con.execute("SELECT status, COUNT(*) c FROM queue_jobs GROUP BY status"):
            out[r["status"]] = r["c"]
    finally:
        con.close()
    return out