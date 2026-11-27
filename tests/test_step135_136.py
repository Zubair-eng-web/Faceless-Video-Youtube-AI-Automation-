import pathlib
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.create_routes import register_create_routes
from app.core import db
from app.services import create_studio as cs

ROOT = pathlib.Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend" / "src"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class FakeClient:
    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        return schema(text="  Hello world  ")


@pytest.fixture
def client(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    app = FastAPI()
    register_create_routes(app, p, client_factory=lambda: FakeClient(), image_fn=lambda prompt: PNG,
                           base=tmp_path / "create")
    return TestClient(app), p


def test_image_roundtrip_and_file_serving(client):
    c, _ = client
    r = c.post("/create/image", json={"prompt": "a red moon"}).json()
    assert r["name"].endswith(".png")
    assert c.get("/create/file/" + r["name"]).content == PNG
    assert c.get("/create/file/bad name.png").status_code == 404
    assert c.get("/create/file/missing.png").status_code == 404
    assert c.post("/create/image", json={"prompt": "a"}).status_code == 422


def test_content(client):
    c, _ = client
    assert c.post("/create/content", json={"kind": "post", "topic": "Mars dust"}).json()["text"] == "Hello world"
    assert c.post("/create/content", json={"kind": "bogus", "topic": "Mars dust"}).status_code == 422


def test_thumbnail_validation(client):
    c, p = client
    assert c.post("/create/thumbnail", json={"video_id": 999, "text": "Hi"}).status_code == 404
    vid = db.create_job(p, None, "Moon", "English")
    assert c.post("/create/thumbnail", json={"video_id": vid, "text": "Hi"}).status_code == 422


def test_service_rules(tmp_path):
    with pytest.raises(ValueError):
        cs.make_custom_thumbnail("x.mp4", "one two three four five six seven eight nine", tmp_path)
    with pytest.raises(FileNotFoundError):
        cs.make_custom_thumbnail(str(tmp_path / "none.mp4"), "Hi", tmp_path)
    assert cs.NON_LATIN.search("\u062e\u0627\u0645\u0648\u0634") and not cs.NON_LATIN.search("Hello")


def test_frontend_and_wiring():
    for page in ("Videos.jsx", "Approvals.jsx"):
        assert "<DeleteButton" in (FRONT / "pages" / page).read_text(encoding="utf-8-sig")
    assert "/create/thumbnail" in (FRONT / "pages" / "CreateStudio.jsx").read_text(encoding="utf-8-sig")
    assert 'id: "studio"' in (FRONT / "App.jsx").read_text(encoding="utf-8-sig")
    m = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert m.count("register_create_routes(app, path") == 1