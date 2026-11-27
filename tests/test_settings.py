from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.settings_routes import register_settings_routes
from app.services import app_settings as aps


def _client(tmp_path, text="GEMINI_API_KEY=secret123\nAUTO_PRODUCE=true\nPIXABAY_API_KEY=pix\n"):
    env = tmp_path / ".env"
    env.write_text(text, encoding="utf-8")
    app = FastAPI()
    register_settings_routes(app, env)
    return TestClient(app), env


def test_get_defaults_and_values(tmp_path):
    c, _ = _client(tmp_path)
    v = c.get("/settings/app").json()["values"]
    assert v["AUTO_PRODUCE"] is True and v["AUTO_PUBLISH"] is False and v["DEFAULT_PRIVACY"] == "private"
    assert v["DAILY_UPLOAD_LIMIT"] == 5


def test_update_keeps_other_lines_and_secrets(tmp_path):
    c, env = _client(tmp_path)
    r = c.post("/settings/app", json={"AUTO_PRODUCE": False, "DAILY_UPLOAD_LIMIT": 3, "DEFAULT_PRIVACY": "unlisted"})
    assert r.status_code == 200 and r.json()["values"]["AUTO_PRODUCE"] is False
    text = env.read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=secret123" in text and "PIXABAY_API_KEY=pix" in text
    assert "AUTO_PRODUCE=false" in text and "DAILY_UPLOAD_LIMIT=3" in text and text.count("AUTO_PRODUCE") == 1


def test_rejects_unsafe_or_invalid(tmp_path):
    c, env = _client(tmp_path)
    before = env.read_text(encoding="utf-8")
    for body in ({"GEMINI_API_KEY": "x"}, {"DEFAULT_PRIVACY": "secret"}, {"DAILY_UPLOAD_LIMIT": 99}, {"AUTO_PUBLISH": "maybe"}, {}):
        assert c.post("/settings/app", json=body).status_code == 422
    assert env.read_text(encoding="utf-8") == before
