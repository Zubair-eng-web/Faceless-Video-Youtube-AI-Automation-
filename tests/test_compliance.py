import json
import sqlite3

from app.services import compliance as c


def make_db(tmp_path, rows):
    p = tmp_path / "t.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE videos (id INTEGER PRIMARY KEY, seo_json TEXT, run_dir TEXT, status TEXT)")
    con.executemany("INSERT INTO videos VALUES (?, ?, ?, ?)", rows)
    con.commit()
    con.close()
    return p


def make_run(tmp_path, name, prefix):
    d = tmp_path / name
    d.mkdir()
    text = " ".join(f"{prefix}{i}" for i in range(40))
    (d / "storyboard.json").write_text(json.dumps({"scenes": [{"narration": text}]}), encoding="utf-8")
    return str(d)


def seo(title):
    return json.dumps({"title": title})


def test_similarity():
    a = " ".join(f"w{i}" for i in range(40))
    b = " ".join(f"x{i}" for i in range(40))
    assert c.similarity(a, a) == 1.0
    assert c.similarity(a, b) < 0.2


def test_unlicensed_tracks(tmp_path):
    m = tmp_path / "music"
    (m / "calm").mkdir(parents=True)
    (m / "calm" / "a.mp3").write_bytes(b"x")
    (m / "LICENSES.md").write_text("| b.mp3 | src |", encoding="utf-8")
    assert c.unlicensed_tracks(m) == ["a.mp3"]
    (m / "LICENSES.md").write_text("| a.mp3 | src |", encoding="utf-8")
    assert c.unlicensed_tracks(m) == []


def test_ok_when_no_data(tmp_path):
    db = make_db(tmp_path, [])
    rep = c.check_compliance(db, {"id": 1, "seo_json": None, "run_dir": None}, music_dir=tmp_path / "none")
    assert rep["ok"] and not rep["blocking"]


def test_blocks_duplicate_title(tmp_path):
    db = make_db(tmp_path, [(2, seo("Why The Sky Is Blue!"), None, "published")])
    rep = c.check_compliance(db, {"id": 1, "seo_json": seo("why the sky is blue"), "run_dir": None},
                             music_dir=tmp_path / "none")
    assert not rep["ok"]
    assert "#2" in rep["blocking"][0]


def test_ignores_failed_and_rejected(tmp_path):
    db = make_db(tmp_path, [(2, seo("Same"), None, "failed"), (3, seo("Same"), None, "rejected")])
    rep = c.check_compliance(db, {"id": 1, "seo_json": seo("Same"), "run_dir": None}, music_dir=tmp_path / "none")
    assert rep["ok"]


def test_blocks_similar_script(tmp_path):
    other = make_run(tmp_path, "r2", "w")
    mine = make_run(tmp_path, "r1", "w")
    db = make_db(tmp_path, [(2, seo("A"), other, "published")])
    rep = c.check_compliance(db, {"id": 1, "seo_json": seo("B"), "run_dir": mine}, music_dir=tmp_path / "none")
    assert not rep["ok"]
    assert "script" in rep["blocking"][0]


def test_different_script_passes(tmp_path):
    other = make_run(tmp_path, "r2", "alpha")
    mine = make_run(tmp_path, "r1", "beta")
    db = make_db(tmp_path, [(2, seo("A"), other, "published")])
    rep = c.check_compliance(db, {"id": 1, "seo_json": seo("B"), "run_dir": mine}, music_dir=tmp_path / "none")
    assert rep["ok"] and not rep["warnings"]


def test_blocks_unlicensed_music(tmp_path):
    m = tmp_path / "music"
    m.mkdir()
    (m / "song.mp3").write_bytes(b"x")
    db = make_db(tmp_path, [])
    rep = c.check_compliance(db, {"id": 1, "seo_json": None, "run_dir": None}, music_dir=m)
    assert not rep["ok"]


def test_guard_switch(monkeypatch):
    monkeypatch.setenv("COMPLIANCE_GUARD", "false")
    assert c.guard_enabled() is False
    monkeypatch.setenv("COMPLIANCE_GUARD", "true")
    assert c.guard_enabled() is True

def test_default_music_dir(tmp_path):
    """music_dir diye baghair bhi crash nahi hona chahiye (asli publish ka raasta)."""
    db = make_db(tmp_path, [])
    rep = c.check_compliance(db, {"id": 1, "seo_json": None, "run_dir": None})
    assert isinstance(rep["ok"], bool)


def test_setting_helper():
    assert c.setting("NO_SUCH_SETTING_XYZ", "fallback") == "fallback"
