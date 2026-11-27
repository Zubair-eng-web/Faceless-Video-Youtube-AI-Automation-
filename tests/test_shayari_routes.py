import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.shayari_routes import register_shayari_routes
from app.core import db
from dashboard.shayari_panel import build_rights

BODY = {"text": "The night is quiet and slow\nMy heart is soft and low\n\nThe moon is far away\nI wait for you to stay",
        "rights": {"type": "original", "confirmed_original": True}}


def _client(tmp_path, runner=None):
    path = tmp_path / "t.db"
    db.init_db(path)
    app = FastAPI()
    register_shayari_routes(app, path, runner=runner or (lambda **k: (_ for _ in ()).throw(RuntimeError("boom"))))
    return TestClient(app), path


def test_disabled_returns_403(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "false")
    c, _ = _client(tmp_path)
    assert c.post("/shayari/analyze", json=BODY).status_code == 403


def test_analyze_ok(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "true")
    c, _ = _client(tmp_path)
    r = c.post("/shayari/analyze", json=BODY)
    assert r.status_code == 200
    assert r.json()["units"] == 2 and r.json()["rights_check"]["ok"]


def test_generate_without_rights_is_422(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "true")
    c, _ = _client(tmp_path)
    assert c.post("/shayari/generate", json={"text": BODY["text"]}).status_code == 422


def test_generate_failure_marks_video_failed(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "true")
    c, path = _client(tmp_path)
    r = c.post("/shayari/generate", json=BODY)
    assert r.status_code == 202
    assert db.get_video(path, r.json()["id"])["status"] == "failed"


def test_build_rights_helper():
    r = build_rights("public_domain", "Poet", death_year=1900, source="Edition 1")
    assert r == {"type": "public_domain", "poet": "Poet", "death_year": 1900, "source": "Edition 1"}
    assert build_rights("original", confirmed_original=True) == {"type": "original", "confirmed_original": True}