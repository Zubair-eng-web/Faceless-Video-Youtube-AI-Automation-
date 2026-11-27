import json
import sqlite3

import pytest
from fastapi import FastAPI

from app.api.originality_routes import register_originality_routes
from app.services import compliance, originality as o


class FakeGemini:
    def __init__(self, **kw):
        self.draft = o.OriginalityDraft(**{**dict(score=8, has_own_angle=True, is_generic_summary=False,
                                                  strengths=["a"], weaknesses=["b"], suggestions=["c"]), **kw})
        self.calls = 0

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.calls += 1
        assert "SCRIPT:" in prompt
        return self.draft


def make_run(tmp_path):
    d = tmp_path / "run"
    d.mkdir()
    text = " ".join(f"word{i}" for i in range(40))
    (d / "storyboard.json").write_text(json.dumps({"scenes": [{"narration": text}]}), encoding="utf-8")
    return d


def video(d):
    return {"id": 1, "topic": "t", "run_dir": str(d)}


def test_ok_and_saved(tmp_path):
    d = make_run(tmp_path)
    g = FakeGemini()
    rep = o.check_originality(video(d), g)
    assert rep["verdict"] == "ok" and g.calls == 1
    assert o.load_report(d)["score"] == 8


def test_score_clamped(tmp_path):
    d = make_run(tmp_path)
    assert o.check_originality(video(d), FakeGemini(score=99))["score"] == 10


def test_weak_when_low_score(tmp_path):
    d = make_run(tmp_path)
    assert o.check_originality(video(d), FakeGemini(score=3))["verdict"] == "weak"


def test_weak_when_generic(tmp_path):
    d = make_run(tmp_path)
    assert o.check_originality(video(d), FakeGemini(is_generic_summary=True))["verdict"] == "weak"


def test_no_script_raises(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    with pytest.raises(ValueError):
        o.check_originality(video(d), FakeGemini())


def test_compliance_warns_on_weak(tmp_path):
    d = make_run(tmp_path)
    o.check_originality(video(d), FakeGemini(score=2))
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE videos (id INTEGER PRIMARY KEY, seo_json TEXT, run_dir TEXT, status TEXT)")
    con.commit()
    con.close()
    rep = compliance.check_compliance(db, {"id": 1, "seo_json": None, "run_dir": str(d)},
                                      music_dir=tmp_path / "none")
    assert rep["ok"]
    assert any("originality" in w for w in rep["warnings"])


def test_routes_registered(tmp_path):
    app = FastAPI()
    register_originality_routes(app, tmp_path / "x.db")
    paths = {r.path for r in app.routes}
    assert "/videos/{video_id}/originality" in paths