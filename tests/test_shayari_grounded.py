import json

from app.services import shayari_checklist as cl
from app.services import shayari_grounded as g


def _run(tmp_path, rights_type="original"):
    run = tmp_path / "runs" / "r1"
    run.mkdir(parents=True)
    poem = {"language": "English", "text": "a b c d e f", "units": [{"index": 1, "lines": ["a b c"], "text": "a b c", "word_count": 3}],
            "rights": {"type": rights_type, "confirmed_original": True, "poet": "P", "source": "s", "death_year": 1800,
                       "license_note": "permission ok"}}
    (run / "shayari_poem.json").write_text(json.dumps(poem), encoding="utf-8")
    return run


def _fn(payload):
    return lambda prompt: ("```json\n" + json.dumps(payload) + "\n```", ["Site - http://x"])


def test_parse_handles_fences_and_garbage():
    assert g.parse('text {"verdict": "original"} end')["verdict"] == "original"
    assert g.parse("koi json nahi") is None


def test_likely_copy_blocks_original_rights(tmp_path):
    run = _run(tmp_path)
    r = g.check_grounded(run, grounded_fn=_fn({"verdict": "likely_copy", "confidence": 9,
                                               "matched_work": "Famous", "matched_author": "X", "explanation": "e"}))
    assert r["checked"] and (run / g.REPORT_FILE).exists()
    rep = cl.build_checklist(tmp_path / "t.db", str(run), runs_root=tmp_path / "runs")
    assert any(b.startswith("grounded:") for b in rep["blocking"])


def test_likely_copy_only_warns_for_public_domain(tmp_path):
    run = _run(tmp_path, "public_domain")
    g.check_grounded(run, grounded_fn=_fn({"verdict": "likely_copy", "confidence": 9, "matched_work": "W"}))
    rep = cl.build_checklist(tmp_path / "t.db", str(run), runs_root=tmp_path / "runs")
    assert not any(b.startswith("grounded:") for b in rep["blocking"])
    assert any(w.startswith("grounded:") for w in rep["warnings"])


def test_search_failure_is_warning_not_block(tmp_path):
    run = _run(tmp_path)

    def boom(prompt):
        raise RuntimeError("down")

    r = g.check_grounded(run, grounded_fn=boom)
    assert not r["checked"]
    rep = cl.build_checklist(tmp_path / "t.db", str(run), runs_root=tmp_path / "runs")
    assert not any(b.startswith("grounded:") for b in rep["blocking"])
    assert any("grounded check chal nahi saka" in w for w in rep["warnings"])


def test_not_run_yet_is_warning(tmp_path):
    run = _run(tmp_path)
    rep = cl.build_checklist(tmp_path / "t.db", str(run), runs_root=tmp_path / "runs")
    assert any("grounded (web) check abhi nahi hua" in w for w in rep["warnings"])