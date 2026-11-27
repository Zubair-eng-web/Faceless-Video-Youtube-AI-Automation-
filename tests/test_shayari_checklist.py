import json

from app.services import compliance, shayari_checklist as cl, shayari_ledger as ledger


def _run(tmp_path):
    run = tmp_path / "runs" / "r1"
    run.mkdir(parents=True)
    poem = {"language": "English", "text": "a b c d e f", "units": [{"index": 1, "lines": ["a b c"], "text": "a b c", "word_count": 3}],
            "rights": {"type": "original", "confirmed_original": True}}
    (run / "shayari_poem.json").write_text(json.dumps(poem), encoding="utf-8")
    return run


def test_checklist_blocks_until_ticked(tmp_path):
    run = _run(tmp_path)
    db = tmp_path / "t.db"
    ledger.record_asset(db, "voice", "voiceover.mp3", "edge", "UNVERIFIED: x", run_dir=str(run))
    rep = cl.build_checklist(db, str(run), runs_root=tmp_path / "runs")
    assert not rep["ok"]
    assert any("awaaz" in b for b in rep["blocking"])
    for key in cl.MANUAL:
        cl.set_tick(run, key, True)
    rep = cl.build_checklist(db, str(run), runs_root=tmp_path / "runs")
    assert rep["ok"], rep["blocking"]


def test_bad_tick_name():
    import pytest
    with pytest.raises(ValueError):
        cl.set_tick(".", "nope")


def test_compliance_runs_checklist_for_shayari_video(tmp_path):
    run = _run(tmp_path)
    report = compliance.check_compliance(tmp_path / "t.db", {"id": None, "run_dir": str(run), "seo_json": None},
                                         music_dir=tmp_path / "nomusic")
    assert any("manual tick" in b for b in report["blocking"])