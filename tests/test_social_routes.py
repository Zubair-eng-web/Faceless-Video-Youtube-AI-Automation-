from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.social_routes import register_social_routes


def client():
    app = FastAPI()
    register_social_routes(app)
    return TestClient(app)


def test_presets_route():
    r = client().get("/social/presets")
    assert r.status_code == 200
    assert len(r.json()["presets"]) == 3


def test_validate_route():
    r = client().post("/social/validate", json={"preset": "youtube_long", "metadata": {"title": "x"}})
    assert r.status_code == 200
    assert r.json()["ready"] is False


def test_validate_unknown_preset():
    r = client().post("/social/validate", json={"preset": "nope", "metadata": {}})
    assert r.status_code == 400