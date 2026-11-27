import json
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core import db
from app.services import story_intel as si
from app.api.story_intel_routes import register_story_intel_routes


def sc(n, text, q="query", dur=4.0):
    return {"number": n, "narration": text, "visual_description": "v", "search_query": q, "duration": dur}


def codes(board):
    return [i["code"] for i in si.analyze(board)["issues"]]


def test_clean_board():
    b = {"scenes": [sc(1, "The moon has no air at all", "moon"), sc(2, "Mars looks red because of rust", "mars")]}
    r = si.analyze(b)
    assert r["score"] == 100 and r["passed"]


def test_empty_and_numbering():
    b = {"scenes": [sc(1, ""), sc(3, "A full sentence goes right here")]}
    c = codes(b)
    assert "empty_scene" in c and "numbering" in c


def test_duplicate_and_near_duplicate():
    b = {"scenes": [sc(1, "Water covers most of the earth surface", "a"),
                    sc(2, "Water covers most of the earth surface", "b"),
                    sc(3, "Water covers most of the earth surface today", "c")]}
    c = codes(b)
    assert "duplicate_dialogue" in c and "repetition" in c


def test_pace_and_long_and_visual():
    long_text = " ".join(["word"] * 50)
    b = {"scenes": [sc(1, long_text, "same", 5.0), sc(2, "short line of text here ok", "same", 4.0)]}
    c = codes(b)
    assert "long_scene" in c and "fast_pace" in c and "duplicate_visual" in c


def test_repetitive_opening():
    b = {"scenes": [sc(1, "Then he walked far", "a"), sc(2, "Then he ran home", "b"), sc(3, "Then he slept well", "c")]}
    assert "repetitive_opening" in codes(b)


def test_urdu_words():
    b = {"scenes": [sc(1, "انسانی تاریخ کا آغاز ہوا", "a"), sc(2, "انسانی تاریخ کا آغاز ہوا", "b")]}
    assert "duplicate_dialogue" in codes(b)


class FakeClient:
    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        return schema(scenes=[{"number": 1, "character": "Narrator", "emotion": "calm", "camera": "slow zoom"}],
                      continuity_notes=["none"])


class BrokenClient:
    def generate_json(self, *a, **k):
        raise RuntimeError("quota")


def make(tmp_path, factory):
    p = tmp_path / "s.db"
    db.init_db(p)
    run = tmp_path / "run"
    run.mkdir()
    (run / "storyboard.json").write_text(json.dumps({"title": "T", "language": "English",
                                                      "scenes": [sc(1, "The moon has no air at all", "moon")]}), encoding="utf-8")
    vid = db.create_job(p, None, "Moon", "English")
    db.set_run_dir(p, vid, str(run))
    app = FastAPI()
    register_story_intel_routes(app, p, client_factory=factory)
    return TestClient(app), vid, run


def test_routes_analysis_and_annotate(tmp_path):
    c, vid, run = make(tmp_path, lambda: FakeClient())
    r = c.get(f"/videos/{vid}/storyboard/analysis").json()
    assert r["score"] == 100 and r["annotations"] is None
    assert c.post(f"/videos/{vid}/storyboard/annotate").status_code == 200
    assert (run / "storyboard_intel.json").exists()
    assert c.get(f"/videos/{vid}/storyboard/analysis").json()["annotations"]["scenes"][0]["character"] == "Narrator"
    assert c.get("/videos/999/storyboard/analysis").status_code == 404


def test_annotate_failure_is_502_and_storyboard_untouched(tmp_path):
    c, vid, run = make(tmp_path, lambda: BrokenClient())
    before = (run / "storyboard.json").read_text(encoding="utf-8")
    assert c.post(f"/videos/{vid}/storyboard/annotate").status_code == 502
    assert (run / "storyboard.json").read_text(encoding="utf-8") == before