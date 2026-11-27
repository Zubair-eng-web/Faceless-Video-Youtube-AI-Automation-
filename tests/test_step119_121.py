import json
from types import SimpleNamespace as NS

from app.services import news_core as nc
from scripts import accept_documentary as ad
from scripts import accept_news as an
from scripts import public_readiness as pr


def test_doc_evaluate_all_ok(tmp_path):
    (tmp_path / "render").mkdir()
    (tmp_path / "render" / "render_report.json").write_text(json.dumps(
        {"actual_seconds": 300, "width": 1920, "height": 1080}))
    (tmp_path / "long_quality.json").write_text(json.dumps({"issues": []}))
    (tmp_path / "long_package.json").write_text(json.dumps(
        {"title": "t", "description": "d", "chapters": [1, 2, 3]}))
    (tmp_path / "documentary_sources.json").write_text(json.dumps(
        {"available": True, "links": ["http://a"], "publishers": ["A"]}))
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    r = ad.evaluate(tmp_path, v, 5)
    assert r["passed"], r


def test_doc_evaluate_error(tmp_path):
    r = ad.evaluate(tmp_path, None, 5, "boom")
    assert not r["passed"] and not r["checks"]["pipeline_completed"]


def test_news_evaluate_error(tmp_path):
    r = an.evaluate(tmp_path, None, None, "boom")
    assert not r["passed"]


def test_news_evaluate_ok(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    t = tmp_path / "t.jpg"
    t.write_bytes(b"x")
    (tmp_path / "voice_report.json").write_text("{}")
    script = NS(speakers=[1, 2], mode="fictional")
    res = NS(video_path=str(v), thumbnail_path=str(t), status="ready", duration=60.0,
             quality=NS(ok=True), seo=NS(description="Voices are AI-generated (synthetic)."))
    import app.services.news_core as core
    orig = core.label_text
    core.label_text = lambda s: "FICTIONAL"
    try:
        r = an.evaluate(tmp_path, script, res)
    finally:
        core.label_text = orig
    assert r["passed"], r


def test_readiness_helpers(tmp_path):
    assert pr.parse_natija("Natija: tayar")
    assert not pr.parse_natija("Natija: 1 masla(e)")
    assert pr.summarize({"a": (True, []), "b": (False, [])})["problems"] == ["b"]
    d = tmp_path / "output" / "acceptance" / "news_x"
    d.mkdir(parents=True)
    (d / "news_acceptance.json").write_text(json.dumps({"passed": True}))
    assert pr.acceptance_reports(tmp_path) == {"news_x": True}
