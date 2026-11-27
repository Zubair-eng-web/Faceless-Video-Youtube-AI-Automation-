import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core import db
from app.services import qa_score as qa
from app.api.qa_routes import register_qa_routes


def make_run(tmp_path, issues, stats=None, clips=None):
    d = tmp_path / "run"
    d.mkdir(exist_ok=True)
    (d / "quality.json").write_text(json.dumps({"issues": issues, "stats": stats or {"width": 1080, "height": 1920}}), encoding="utf-8")
    if clips is not None:
        (d / "clips.json").write_text(json.dumps(clips), encoding="utf-8")
    return d


def test_perfect_score(tmp_path):
    r = qa.build_qa(make_run(tmp_path, []))
    assert r["score"] == 100 and r["grade"] == "A" and r["passed"]


def test_penalties_and_categories(tmp_path):
    issues = [{"level": "error", "code": "black_frames", "message": "x"},
              {"level": "warning", "code": "long_silence", "message": "y"}]
    r = qa.build_qa(make_run(tmp_path, issues))
    assert r["score"] == 81 and r["errors"] == 1 and not r["passed"]
    assert r["categories"]["video"] == 85 and r["categories"]["audio"] == 96


def test_unavailable(tmp_path):
    assert qa.build_qa(tmp_path)["available"] is False


def test_aspect_ratio_warning(tmp_path):
    r = qa.build_qa(make_run(tmp_path, [], stats={"width": 1000, "height": 1000}))
    assert any(i["code"] == "aspect_ratio" for i in r["issues"])


def test_landscape_ok(tmp_path):
    r = qa.build_qa(make_run(tmp_path, [], stats={"width": 1920, "height": 1080}))
    assert r["score"] == 100


def test_duplicate_scenes(tmp_path):
    clips = [{"scene_number": 1, "clip_id": 5}, {"scene_number": 2, "clip_id": 5}, {"scene_number": 3, "clip_id": 6}]
    r = qa.build_qa(make_run(tmp_path, [], clips=clips))
    assert [i["code"] for i in r["issues"]] == ["duplicate_scenes"]


def test_score_floor(tmp_path):
    issues = [{"level": "error", "code": "missing_clip", "message": "m"}] * 10
    assert qa.build_qa(make_run(tmp_path, issues))["score"] == 0


def test_review_roundtrip(tmp_path):
    p = tmp_path / "q.db"
    qa.init_reviews(p)
    with pytest.raises(ValueError):
        qa.set_review(p, 1, "x", "maybe")
    qa.set_review(p, 1, "black_frames", "accepted", "intro fade")
    qa.set_review(p, 1, "black_frames", "needs_fix", "recheck")
    assert qa.get_reviews(p, 1)["black_frames"]["status"] == "needs_fix"


def test_routes(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    run = make_run(tmp_path, [{"level": "error", "code": "black_frames", "message": "x"}])
    vid = db.create_job(p, None, "Moon", "English")
    db.set_run_dir(p, vid, str(run))
    app = FastAPI()
    register_qa_routes(app, p)
    c = TestClient(app)
    r = c.get(f"/videos/{vid}/qa").json()
    assert r["available"] and r["unreviewed_errors"] == 1
    assert c.post(f"/videos/{vid}/qa/review", json={"code": "nope", "status": "accepted"}).status_code == 422
    assert c.post(f"/videos/{vid}/qa/review", json={"code": "black_frames", "status": "accepted", "note": "ok"}).status_code == 200
    assert c.get(f"/videos/{vid}/qa").json()["unreviewed_errors"] == 0
    assert c.get("/videos/999/qa").status_code == 404
    assert c.get("/qa").status_code == 200