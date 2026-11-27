import json
import sqlite3
import threading
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import queue_routes as qr
from app.api.cost_routes import register_cost_routes
from app.core import db
from app.services import cost_breakdown as cb
from app.services import long_pipeline as lp
from app.services import notifications as nf
from app.services import queue_notify as qn
from app.services import render_queue as rq


@pytest.fixture
def env(tmp_path, monkeypatch):
    p = tmp_path / "a.db"
    db.init_db(p)
    rq.init_queue(p)
    calls = {}
    monkeypatch.setattr(db, "finish_video", lambda path, vid, res: calls.setdefault("finished", (vid, res)))
    return p, calls, tmp_path


def test_long_handler_runs_pipeline(env, monkeypatch):
    p, calls, tmp = env
    monkeypatch.setattr(lp, "default_long_runner", lambda **kw: calls.update(kw) or "RESULT")
    job = rq.enqueue(p, "long", "Moon landing", None, json.dumps({"language": "English", "minutes": 5}))
    out = qr.make_handler(p, output_dir=tmp, lock=threading.Lock())(job)
    assert calls["minutes"] == 5 and calls["finished"][1] == "RESULT"
    assert (Path(calls["run_dir"]) / "long_params.json").exists()
    assert rq.get_job(p, job["id"])["video_id"] == out["video_id"]


def test_long_failure_marks_video_failed_and_retry_reuses_it(env, monkeypatch):
    p, calls, tmp = env

    def boom(**kw):
        raise RuntimeError("tts down")
    monkeypatch.setattr(lp, "default_long_runner", boom)
    job = rq.enqueue(p, "long", "Mars", None, json.dumps({"minutes": 4}))
    h = qr.make_handler(p, output_dir=tmp, lock=threading.Lock())
    with pytest.raises(RuntimeError):
        h(job)
    vid = rq.get_job(p, job["id"])["video_id"]
    assert db.get_video(p, vid)["status"] == "failed"
    monkeypatch.setattr(lp, "default_long_runner", lambda **kw: "OK")
    out = h(rq.get_job(p, job["id"]))
    assert out["video_id"] == vid and calls["finished"][0] == vid


def test_multi_requires_approved_state(tmp_path):
    p = tmp_path / "m.db"
    app = FastAPI()
    qr.register_queue_routes(app, p, start_worker=False)
    c = TestClient(app)
    assert c.post("/queue", json={"kind": "multi", "state": {}}).status_code == 409
    assert c.post("/queue", json={"kind": "long", "topic": "ab"}).status_code == 422
    assert c.post("/queue", json={"kind": "long", "topic": "Black holes"}).status_code == 201


def test_queue_failure_notification_dedupe(tmp_path):
    p = tmp_path / "n.db"
    rq.init_queue(p)
    j = rq.enqueue(p, "short", "Moon")
    rq._set(p, j["id"], status="failed", error="boom")
    assert qn.sync_queue(p) == 1 and qn.sync_queue(p) == 0
    assert nf.list_items(p)[0]["title"].startswith("Queue job failed")
    assert qn.sync_queue(tmp_path / "none.db") == 0


def test_cost_breakdown(tmp_path):
    p = tmp_path / "c.db"
    db.init_db(p)
    ch = db.create_channel(p, "Space", "space")
    a = db.create_job(p, ch["id"], "Moon", "English")
    b = db.create_job(p, ch["id"], "Mars", "English")
    run = tmp_path / "run"
    run.mkdir()
    (run / "long_params.json").write_text("{}", encoding="utf-8")
    con = sqlite3.connect(p)
    con.execute("UPDATE videos SET status='published', youtube_id='x' WHERE id=?", (a,))
    con.execute("UPDATE videos SET status='failed', run_dir=? WHERE id=?", (str(run), b))
    con.commit()
    con.close()
    r = cb.build(p)
    g = r["channels"][0]
    assert g["videos"] == 2 and g["short"] == 1 and g["long"] == 1 and g["failed"] == 1
    assert g["est_gemini_requests"] == cb.SHORT_REQUESTS + cb.LONG_REQUESTS and g["est_youtube_units"] == 1600
    app = FastAPI()
    register_cost_routes(app, p)
    assert TestClient(app).get("/cost/breakdown").status_code == 200


def test_frontend_wiring():
    root = Path(__file__).resolve().parents[1]
    q = (root / "frontend" / "src" / "pages" / "Queue.jsx").read_text(encoding="utf-8-sig")
    c = (root / "frontend" / "src" / "pages" / "Cost.jsx").read_text(encoding="utf-8-sig")
    m = (root / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert 'value="long"' in q and "<CostBreakdown />" in c
    assert m.count("register_cost_routes(app, path") == 1 and "register_queue_routes" in m