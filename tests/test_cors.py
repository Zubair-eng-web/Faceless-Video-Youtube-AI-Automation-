from fastapi.testclient import TestClient

from app.api.main import create_app


def _client(tmp_path):
    return TestClient(create_app(tmp_path / "t.db", runner=lambda **k: None))


def test_react_dev_origin_is_allowed(tmp_path):
    r = _client(tmp_path).get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_other_origin_is_not_allowed(tmp_path):
    r = _client(tmp_path).get("/health", headers={"Origin": "http://evil.example"})
    assert r.headers.get("access-control-allow-origin") is None