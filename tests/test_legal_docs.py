import json
import sqlite3

import pytest

from app.services import legal_docs as ld


def make_db(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE videos (id INTEGER, title TEXT, user_id TEXT, access_token TEXT)")
    con.execute("CREATE TABLE settings (k TEXT, v TEXT)")
    con.executemany("INSERT INTO videos VALUES (?,?,?,?)",
                    [(1, "a", "u1", "SECRET1"), (2, "b", "u2", "SECRET2")])
    con.execute("INSERT INTO settings VALUES ('x','y')")
    con.commit()
    con.close()


def test_write_all(tmp_path):
    paths = ld.write_all(str(tmp_path), "Me", "me@example.com")
    assert len(paths) == 3
    text = (tmp_path / "PRIVACY_TEMPLATE.md").read_text(encoding="utf-8")
    assert "me@example.com" in text and "TEMPLATE" in text
    assert "Gemini" in (tmp_path / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


def test_export_skips_secrets(tmp_path):
    db = str(tmp_path / "a.db")
    make_db(db)
    out = str(tmp_path / "out.json")
    counts = ld.export_data(db, out)
    data = json.loads(open(out, encoding="utf-8").read())
    assert counts["videos"] == 2
    assert "access_token" not in data["videos"][0]
    assert "SECRET1" not in open(out, encoding="utf-8").read()


def test_export_one_user(tmp_path):
    db = str(tmp_path / "a.db")
    make_db(db)
    out = str(tmp_path / "out.json")
    counts = ld.export_data(db, out, user_id="u1")
    assert counts == {"videos": 1}


def test_delete_dry_run_then_real(tmp_path):
    db = str(tmp_path / "a.db")
    make_db(db)
    assert ld.delete_user_data(db, "u1", dry_run=True) == {"videos": 1}
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 2
    con.close()
    ld.delete_user_data(db, "u1", dry_run=False)
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 1
    con.close()


def test_delete_needs_user(tmp_path):
    db = str(tmp_path / "a.db")
    make_db(db)
    with pytest.raises(ValueError):
        ld.delete_user_data(db, "")


def test_missing_db(tmp_path):
    with pytest.raises(FileNotFoundError):
        ld.export_data(str(tmp_path / "none.db"), str(tmp_path / "o.json"))