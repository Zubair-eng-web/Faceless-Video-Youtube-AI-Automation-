import sqlite3

from app.services import gemini_client as g


def make_db(tmp_path):
    p = tmp_path / "g.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE gemini_usage (user_id TEXT NOT NULL, day TEXT NOT NULL, "
                "requests INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user_id, day))")
    con.commit()
    con.close()
    return p


def total(p):
    con = sqlite3.connect(p)
    n = con.execute("SELECT COALESCE(SUM(requests), 0) FROM gemini_usage").fetchone()[0]
    con.close()
    return n


def test_counts_without_login(tmp_path, monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    p = make_db(tmp_path)
    g._count_usage(p)
    g._count_usage(p)
    assert total(p) == 2


def test_no_count_under_pytest(tmp_path):
    p = make_db(tmp_path)
    g._count_usage(p)
    assert total(p) == 0


def test_missing_table_does_not_crash(tmp_path, monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    g._count_usage(tmp_path / "none.db")