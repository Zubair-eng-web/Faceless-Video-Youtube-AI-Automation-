from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core import db

ROOT = Path(__file__).resolve().parent.parent


def test_page_registered_and_never_stores_key():
    page = (ROOT / "frontend/src/pages/GeminiKey.jsx").read_text(encoding="utf-8")
    assert "/settings/gemini" in page and 'type="password"' in page
    assert "localStorage" not in page and "sessionStorage" not in page
    app = (ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")
    assert 'id: "gemini"' in app and "GeminiKey.jsx" in app


def test_bad_key_rejected_before_any_network(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    client = TestClient(create_app(db_path=path))
    r = client.post("/settings/gemini", json={"key": "short"})
    assert r.status_code == 422