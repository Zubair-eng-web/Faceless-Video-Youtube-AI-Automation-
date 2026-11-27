import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.library_routes import register_library_routes


@pytest.fixture()
def client(tmp_path):
    app = FastAPI()
    register_library_routes(app, tmp_path / "r.db")
    return TestClient(app)


def make(client, **over):
    body = {"kind": "narrator", "name": "Main", "language": "English"}
    body.update(over)
    return client.post("/library/profiles", json=body)


def test_profile_crud(client):
    r = make(client, rate_pct=-5)
    assert r.status_code == 201
    pid = r.json()["id"]
    assert r.json()["rate"] == "-5%"
    assert client.get("/library/profiles").json()[0]["id"] == pid
    assert client.get("/library/profiles", params={"kind": "host"}).json() == []
    assert client.get("/library/profiles/%d" % pid).json()["name"] == "Main"
    u = client.put("/library/profiles/%d" % pid, json={"name": "Main 2", "pitch_hz": 2})
    assert u.status_code == 200 and u.json()["pitch"] == "+2Hz" and u.json()["name"] == "Main 2"
    assert client.delete("/library/profiles/%d" % pid).json() == {"deleted": True}
    assert client.get("/library/profiles/%d" % pid).status_code == 404
    assert client.delete("/library/profiles/%d" % pid).status_code == 404


def test_profile_errors(client):
    assert make(client).status_code == 201
    assert make(client).status_code == 409
    assert make(client, name="B", voice="clone.wav").status_code == 422
    assert make(client, name="C", kind="robot").status_code == 422
    assert client.put("/library/profiles/999", json={"name": "x"}).status_code == 404


def test_voices(client):
    r = client.get("/library/voices", params={"language": "Urdu"})
    assert r.status_code == 200 and "ur-PK-AsadNeural" in r.json()["voices"]
    assert client.get("/library/voices", params={"language": "Klingon"}).status_code == 422


def test_pronunciation_routes(client):
    pid = make(client).json()["id"]
    r = client.post("/library/pronunciations", json={"language": "English", "word": "AI", "spelling": "ay eye"})
    assert r.status_code == 201
    rid = r.json()["id"]
    client.post("/library/pronunciations",
                json={"language": "English", "word": "AI", "spelling": "A I", "profile_id": pid})
    assert len(client.get("/library/pronunciations", params={"language": "English"}).json()) == 2
    g = client.post("/library/pronunciations/apply", json={"text": "AI", "language": "English"})
    assert g.json() == {"text": "ay eye"}
    p = client.post("/library/pronunciations/apply", json={"text": "AI", "language": "English", "profile_id": pid})
    assert p.json() == {"text": "A I"}
    res = client.get("/library/profiles/%d/resolve" % pid, params={"text": "AI"}).json()
    assert res["text"] == "A I" and res["voice"]
    assert client.delete("/library/pronunciations/%d" % rid).json() == {"deleted": True}
    assert client.delete("/library/pronunciations/%d" % rid).status_code == 404
    bad = client.post("/library/pronunciations", json={"language": "Urdu", "word": "x", "spelling": "y", "profile_id": pid})
    assert bad.status_code == 422


def test_assets_routes(client):
    assert client.get("/library/assets").json() == []
    assert client.delete("/library/assets/5").status_code == 404
    assert client.get("/library/assets", params={"kind": "video"}).status_code == 422


def test_main_app_registers_library_routes(tmp_path):
    from app.api.main import create_app
    app = create_app(db_path=tmp_path / "m.db", auto_publish=False, auto_produce=False)
    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/library/profiles" in paths and "/library/pronunciations/apply" in paths