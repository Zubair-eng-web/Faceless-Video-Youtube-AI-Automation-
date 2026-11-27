import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.music_routes import register_music_routes


def test_music_library_search_recommend_and_local_preview(tmp_path):
    root = tmp_path / "music"
    track = root / "calm" / "peace.mp3"
    track.parent.mkdir(parents=True)
    track.write_bytes(b"mp3-data")
    (root / "library.json").write_text(json.dumps({
        "tracks": [{
            "id": "calm/peace.mp3", "title": "Peaceful Piano", "artist": "Artist",
            "description": "Calm reflective score", "categories": ["spiritual-peaceful"],
            "moods": ["calm"], "duration_seconds": 91.25,
            "license": "Verified free license", "license_status": "verified",
            "source_url": "https://example.test/track", "license_url": "https://example.test/license",
        }]
    }), encoding="utf-8")
    app = FastAPI()
    register_music_routes(app, root)
    client = TestClient(app)

    result = client.get("/music/library?q=reflective&category=spiritual-peaceful").json()
    assert result["total"] == 1
    assert result["items"][0]["id"] == "calm/peace.mp3"
    assert "path" not in result["items"][0]
    assert result["items"][0]["duration_seconds"] == 91.25
    assert client.get("/music/recommend", params={"text": "peaceful meditation"}).json()["title"] == "Peaceful Piano"
    preview = client.get("/music/file", params={"id": "calm/peace.mp3"})
    assert preview.status_code == 200 and preview.content == b"mp3-data"


def test_music_preview_rejects_paths_outside_library(tmp_path):
    root = tmp_path / "music"
    root.mkdir()
    outside = tmp_path / "outside.mp3"
    outside.write_bytes(b"private")
    app = FastAPI()
    register_music_routes(app, root)
    client = TestClient(app)
    assert client.get("/music/file", params={"id": "../outside.mp3"}).status_code == 404
    assert client.get("/music/file", params={"id": "missing.mp3"}).status_code == 404
