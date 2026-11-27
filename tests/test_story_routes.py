import json
import threading
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.story_routes import register_story_routes
from app.core import db

TEXT = """Chapter 1: The Storm

Ali walked to the old harbor at dawn. The sea was angry and the sky was dark.

Sara waited at the lighthouse and watched the waves crash against the rocks below.

Chapter 2: The Lighthouse

Ali reached the lighthouse after a long and tiring walk along the rocky shore. Sara opened the heavy door and they climbed the stairs together in silence, listening to the wind outside. At the top, the great lamp was still burning, and the whole dark sea lay quiet below them."""


def make(tmp_path):
    path = tmp_path / "t.db"
    db.init_db(path)
    calls = []

    def fake_runner(run_dir, voice=None, transition=0.4):
        calls.append(run_dir)
        raise RuntimeError("fake fail")

    app = FastAPI()
    register_story_routes(app, path, runner=fake_runner, lock=threading.Lock(), output_dir=tmp_path / "out")
    return TestClient(app), path, calls


def body(**kw):
    return {"title": "Sea Tale", "text": TEXT, "language": "English", **kw}


def test_analyze(tmp_path):
    client, _, _ = make(tmp_path)
    r = client.post("/story/analyze", json=body())
    assert r.status_code == 200
    data = r.json()
    assert data["stats"]["chapters"] == 2 and data["parts"] == [[1, 2]]
    assert client.post("/story/analyze", json={"title": "x", "text": "bohot chhota"}).status_code == 422


def test_generate_needs_rights(tmp_path):
    client, _, _ = make(tmp_path)
    assert client.post("/story/generate", json=body()).status_code == 422
    assert client.post("/story/generate", json=body(rights_confirmed=True, chapters=[9])).status_code == 422


def test_generate_fail_and_resume(tmp_path):
    client, path, calls = make(tmp_path)
    r = client.post("/story/generate", json=body(rights_confirmed=True))
    assert r.status_code == 202
    vid = r.json()["id"]
    d = client.get(f"/videos/{vid}/story").json()
    assert d["status"] == "failed" and "fake fail" in d["error"]
    assert d["stats"]["chapters"] == 2
    run = Path(db.get_video(path, vid)["run_dir"])
    assert (run / "story.json").is_file() and (run / "long_params.json").is_file()
    assert client.post(f"/videos/{vid}/story/resume").status_code == 202
    assert len(calls) == 2


def test_generate_part_saves_chapters(tmp_path):
    client, path, _ = make(tmp_path)
    vid = client.post("/story/generate", json=body(rights_confirmed=True, chapters=[2])).json()["id"]
    run = Path(db.get_video(path, vid)["run_dir"])
    assert json.loads((run / "long_params.json").read_text(encoding="utf-8"))["chapters"] == [2]


def test_unknown_video_404(tmp_path):
    client, _, _ = make(tmp_path)
    assert client.get("/videos/999/story").status_code == 404