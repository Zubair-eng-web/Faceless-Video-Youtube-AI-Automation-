from app.core import db
from app.services import news_core as nc
from app.services import news_pipeline as npl
from tests import news_fakes as nf


def _run(tmp_path, mode):
    s = nc.assign_voices(nf.make_script(mode))
    run = tmp_path / "run"
    nc.save(s, run / npl.SCRIPT_FILE)
    return npl.run_news_from_dir(run, deps=nf.deps(), log=lambda m: None), run


def test_fictional_ready(tmp_path):
    res, run = _run(tmp_path, "fictional")
    assert res.status == "ready" and res.duration == 8.0
    assert "FICTIONAL" in res.seo.description and "AI-generated" in res.seo.description
    assert (run / "news_video.mp4").is_file()


def test_factual_always_needs_review(tmp_path):
    res, _ = _run(tmp_path, "factual")
    assert res.status == "needs_review"
    assert "Report" in res.seo.description


def test_quality_catches_missing_video_and_drift(tmp_path):
    s = nf.make_script()
    q = npl.check_quality(s, tmp_path / "none.mp4", 8.0, lambda p: 8.0)
    assert not q.ok
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    q = npl.check_quality(s, v, 8.0, lambda p: 20.0)
    assert not q.ok and any("farq" in e for e in q.errors)


def test_result_accepted_by_database(tmp_path):
    res, _ = _run(tmp_path, "fictional")
    path = tmp_path / "app.db"
    db.init_db(path)
    vid = db.create_job(path, None, res.topic, res.language)
    db.transition(path, vid, "generating", {"queued"})
    db.finish_video(path, vid, res)
    v = db.get_video(path, vid)
    assert v["status"] == "ready" and v["title"] == res.title