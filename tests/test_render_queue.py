import time
import pytest
from app.services import render_queue as rq
from app.services import jobcontrol as jc


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "problems", lambda: [])
    p = tmp_path / "q.db"
    rq.init_queue(p)
    return p


def test_enqueue_and_duplicate(db):
    j = rq.enqueue(db, "short", "Moon", 1)
    assert j["status"] == "queued"
    with pytest.raises(rq.DuplicateJobError):
        rq.enqueue(db, "short", "Moon", 1)


def test_bad_kind(db):
    with pytest.raises(ValueError):
        rq.enqueue(db, "weird", "x")


def test_process_done(db):
    j = rq.enqueue(db, "short", "A")
    assert rq.process_one(db, lambda job: {"video_id": 7}) == "done"
    got = rq.get_job(db, j["id"])
    assert got["status"] == "done" and got["video_id"] == 7 and got["progress"] == 100


def test_idle_when_empty(db):
    assert rq.process_one(db, lambda j: {}) == "idle"


def test_pause_resume_skips_paused(db):
    j = rq.enqueue(db, "short", "B")
    rq.pause(db, j["id"])
    assert rq.process_one(db, lambda job: {}) == "idle"
    rq.resume(db, j["id"])
    assert rq.process_one(db, lambda job: {}) == "done"


def test_pause_running_not_allowed(db):
    j = rq.enqueue(db, "short", "C")
    rq._set(db, j["id"], status="running")
    with pytest.raises(ValueError):
        rq.pause(db, j["id"])


def test_cancel_queued(db):
    j = rq.enqueue(db, "short", "D")
    assert rq.cancel(db, j["id"])["status"] == "cancelled"
    assert rq.process_one(db, lambda job: {}) == "idle"


def test_auto_retry_then_fail(db, monkeypatch):
    monkeypatch.setenv("QUEUE_MAX_RETRIES", "1")
    j = rq.enqueue(db, "short", "E")

    def boom(job):
        raise RuntimeError("network down")
    assert rq.process_one(db, boom) == "retry"
    assert rq.get_job(db, j["id"])["status"] == "queued"
    assert rq.process_one(db, boom, now=time.time() + 999) == "failed"
    assert rq.get_job(db, j["id"])["status"] == "failed"
    assert any(l["level"] == "error" for l in rq.job_logs(db, j["id"]))


def test_validation_error_not_retried(db):
    j = rq.enqueue(db, "short", "F")

    def bad(job):
        raise ValueError("bad input")
    assert rq.process_one(db, bad) == "failed"


def test_cancelled_by_handler(db):
    j = rq.enqueue(db, "short", "G")

    def stop(job):
        raise jc.JobCancelled("x")
    assert rq.process_one(db, stop) == "cancelled"


def test_blocked_by_resources(db, monkeypatch):
    monkeypatch.setattr(jc, "problems", lambda: ["RAM high"])
    j = rq.enqueue(db, "short", "H")
    assert rq.process_one(db, lambda job: {}) == "blocked"
    assert rq.get_job(db, j["id"])["status"] == "queued"


def test_retry_failed_job(db):
    j = rq.enqueue(db, "short", "I")
    rq._set(db, j["id"], status="failed")
    assert rq.retry(db, j["id"])["status"] == "queued"


def test_mark_stale(db):
    j = rq.enqueue(db, "short", "J")
    rq._set(db, j["id"], status="running")
    assert rq.mark_stale(db) == 1
    assert rq.get_job(db, j["id"])["status"] == "queued"


def test_routes(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.queue_routes import register_queue_routes
    monkeypatch.setattr(jc, "problems", lambda: [])
    app = FastAPI()
    register_queue_routes(app, tmp_path / "r.db", start_worker=False)
    c = TestClient(app)
    r = c.post("/queue", json={"kind": "short", "topic": "Mars"})
    assert r.status_code == 201
    assert c.post("/queue", json={"kind": "short", "topic": "Mars"}).status_code == 409
    assert c.post("/queue", json={"kind": "short"}).status_code == 422
    jid = r.json()["id"]
    assert c.post(f"/queue/{jid}/pause").status_code == 200
    assert c.post(f"/queue/{jid}/resume").status_code == 200
    assert c.get("/queue").json()["summary"]["queued"] == 1
    assert c.get(f"/queue/{jid}/logs").json()["logs"]
    assert c.post("/queue/999/cancel").status_code == 404