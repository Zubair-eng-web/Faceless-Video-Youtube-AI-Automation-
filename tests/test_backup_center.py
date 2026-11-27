import sqlite3
import zipfile
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.services import backup_center as bc
from app.services import jobcontrol as jc
from app.api.backup_routes import register_backup_routes


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "status", lambda: {"busy": False})
    db = tmp_path / "app.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE videos (id INTEGER PRIMARY KEY, status TEXT, error TEXT, updated_at TEXT)")
    con.execute("INSERT INTO videos (status) VALUES ('ready'), ('generating')")
    con.commit()
    con.close()
    return db, tmp_path / "bk"


def rows(db):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT status FROM videos ORDER BY id").fetchall()
    finally:
        con.close()


def test_is_secret():
    for p in (".env", "client_secret.json", "data/tokens/a.json", ".env.local", "x/key.pem"):
        assert bc.is_secret(p)
    assert not bc.is_secret(".env.example") and not bc.is_secret("assets/branding/logo.png")


def test_backup_and_history(env):
    db, bk = env
    info = bc.backup_database(db, bk)
    assert info["kind"] == "database" and (bk / info["name"]).exists()
    assert len(bc.history(bk)) == 1 and bc.disk_usage(bk)["keep"] == 7


def test_retention(env, monkeypatch):
    db, bk = env
    monkeypatch.setenv("BACKUP_KEEP", "2")
    from datetime import datetime, timedelta
    t = datetime(2026, 1, 1)
    for i in range(4):
        bc.backup_database(db, bk, now=lambda i=i: t + timedelta(seconds=i))
    assert len(list(bk.glob("db_*.db"))) == 2


def test_config_backup_excludes_secrets(env, tmp_path):
    root = tmp_path / "proj"
    (root / "assets" / "branding").mkdir(parents=True)
    (root / "assets" / "branding" / "logo.png").write_bytes(b"png")
    (root / "assets" / "branding" / "secret.key").write_text("x")
    (root / ".env.example").write_text("A=1")
    (root / ".env").write_text("GEMINI_API_KEY=SECRET")
    info = bc.backup_config(root, tmp_path / "bk")
    names = zipfile.ZipFile(tmp_path / "bk" / info["name"]).namelist()
    assert ".env.example" in names and "assets/branding/logo.png" in names
    assert ".env" not in names and not any("secret.key" in n for n in names)
    blob = b"".join(zipfile.ZipFile(tmp_path / "bk" / info["name"]).read(n) for n in names)
    assert b"SECRET" not in blob


def test_restore_makes_safety_copy(env):
    db, bk = env
    good = bc.backup_database(db, bk)
    con = sqlite3.connect(db)
    con.execute("DELETE FROM videos")
    con.commit()
    con.close()
    assert rows(db) == []
    out = bc.restore_database(db, good["name"], bk)
    assert len(rows(db)) == 2 and out["safety_backup"].startswith("db_") and "pre-restore" in out["safety_backup"]


def test_restore_rejects_bad_names_and_corrupt(env):
    db, bk = env
    for bad in ("../app.db", "config_1.zip", "db_missing.db", ""):
        with pytest.raises(bc.BackupError):
            bc.restore_database(db, bad, bk)
    bk.mkdir(exist_ok=True)
    (bk / "db_x_manual.db").write_bytes(b"not a database at all")
    with pytest.raises(bc.BackupError):
        bc.restore_database(db, "db_x_manual.db", bk)
    assert len(rows(db)) == 2


def test_restore_blocked_when_busy(env, monkeypatch):
    db, bk = env
    good = bc.backup_database(db, bk)
    monkeypatch.setattr(jc, "status", lambda: {"busy": True})
    with pytest.raises(bc.BackupError):
        bc.restore_database(db, good["name"], bk)
    with pytest.raises(bc.BackupError):
        bc.recover_interrupted(db)


def test_recover_interrupted(env):
    db, _ = env
    assert bc.recover_interrupted(db)["recovered"] == 1
    assert rows(db) == [("ready",), ("failed",)]


def test_routes(env):
    db, bk = env
    app = FastAPI()
    register_backup_routes(app, db, base=bk)
    c = TestClient(app)
    assert c.post("/backups/database").status_code == 201
    assert c.post("/backups/config").status_code == 201
    name = [b["name"] for b in c.get("/backups").json()["backups"] if b["kind"] == "database"][0]
    assert c.post("/backups/restore", json={"name": name}).status_code == 422
    assert c.post("/backups/restore", json={"name": name, "confirm": True}).status_code == 200
    assert c.post("/backups/restore", json={"name": "../x.db", "confirm": True}).status_code == 409
    assert c.post("/backups/recover").status_code == 200