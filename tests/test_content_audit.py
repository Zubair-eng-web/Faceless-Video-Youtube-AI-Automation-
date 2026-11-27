from scripts import content_audit as ca


def mk(tmp_path, files):
    for rel, data in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return tmp_path


def test_music_same_size_marked_duplicate(tmp_path):
    mk(tmp_path, {"calm_a.mp3": b"x" * 10, "dramatic_b.mp3": b"y" * 10, "upbeat_c.mp3": b"z" * 5})
    r = ca.music_report(tmp_path, create_license=False)
    assert len(r["duplicates"]) == 1 and r["total"] == 3


def test_music_hash_named_found(tmp_path):
    mk(tmp_path, {"fma/" + "a" * 32 + ".mp3": b"1", "calm_a.mp3": b"22"})
    assert ca.music_report(tmp_path, create_license=False)["hash_named"] == ["a" * 32 + ".mp3"]


def test_license_template_created_once(tmp_path):
    mk(tmp_path, {"calm_a.mp3": b"1"})
    assert ca.music_report(tmp_path)["license_created"] is True
    r = ca.music_report(tmp_path)
    assert r["license_created"] is False and r["unlisted"] == []


def test_unlisted_track_reported(tmp_path):
    mk(tmp_path, {"calm_a.mp3": b"1", "upbeat_b.mp3": b"22"})
    (tmp_path / "LICENSES.md").write_text("calm_a.mp3 CC0", encoding="utf-8")
    assert ca.music_report(tmp_path)["unlisted"] == ["upbeat_b.mp3"]


def test_summarize_flags_issues():
    text, flagged = ca.summarize({"issues": [1], "score": 8})
    assert flagged and "issues=1" in text
    assert ca.summarize({"issues": []})[1] is False
    assert ca.summarize(None) == ("-", False)


def test_duplicate_titles():
    vids = [{"id": 1, "title": "Black Holes"}, {"id": 2, "title": " black holes "}, {"id": 3, "title": "Mars"}]
    assert ca.find_duplicate_titles(vids) == {"black holes": [1, 2]}


def test_verdict_ok_and_check():
    ok = {"id": 1, "status": "ready", "quality_json": '{"issues": []}', "seo_json": "{}", "run_dir": None}
    assert ca.video_verdict(ok, set())[0] == "OK"
    bad = dict(ok, quality_json='{"issues": ["x"]}')
    assert ca.video_verdict(bad, set())[0] == "CHECK"
    assert ca.video_verdict(dict(ok, status="needs_review"), set())[0] == "CHECK"
