import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import scene_routes as R
from app.services import scene_edit as se


@pytest.fixture
def env(tmp_path, monkeypatch):
    out = tmp_path / "output"
    run = out / "runs" / "r1"
    run.mkdir(parents=True)
    video = {"id": 1, "status": "ready", "run_dir": str(run)}
    monkeypatch.setattr(R.db, "get_video", lambda path, vid: video if vid == 1 else None)
    monkeypatch.setattr(R, "view", lambda *a, **k: None, raising=False)
    app = FastAPI()
    R.register_scene_routes(app, "x.db", output_dir=out)
    return TestClient(app), video, run, monkeypatch


def test_unknown_video_404(env):
    client, *_ = env
    assert client.post("/videos/9/scenes/delete", json={"number": 1}).status_code == 404


def test_busy_video_409(env):
    client, video, *_ = env
    video["status"] = "generating"
    assert client.post("/videos/1/scenes/delete", json={"number": 1}).status_code == 409


def test_run_dir_outside_output_404(env, tmp_path):
    client, video, *_ = env
    other = tmp_path / "elsewhere"
    other.mkdir()
    video["run_dir"] = str(other)
    assert client.post("/videos/1/scenes/delete", json={"number": 1}).status_code == 404


def test_edit_error_becomes_400(env):
    client, video, run, mp = env

    def boom(*a, **k):
        raise se.SceneEditError("Aakhri scene delete nahi ho sakta")

    mp.setattr(se, "delete_scene", boom)
    r = client.post("/videos/1/scenes/delete", json={"number": 1})
    assert r.status_code == 400 and "Aakhri" in r.json()["detail"]


def test_settings_validation(env):
    client, video, run, mp = env
    mp.setattr(se, "load_state", lambda r: (_ for _ in ()).throw(se.SceneEditError("no storyboard")))
    r = client.post("/videos/1/scenes/settings", json={"transition": 99})
    assert r.status_code == 400
    r = client.post("/videos/1/scenes/settings", json={"bogus": 1})
    assert r.status_code == 400


def test_replace_needs_valid_file(env):
    client, *_ = env
    body = {"number": 1, "filename": "x.exe;rm", "data_base64": "AAAA", "license": "own", "owner_confirmed": True}
    assert client.post("/videos/1/scenes/replace-clip", json=body).status_code == 400
    body = {"number": 1, "filename": "a.mp4", "data_base64": "!!notb64", "license": "own", "owner_confirmed": True}
    assert client.post("/videos/1/scenes/replace-clip", json=body).status_code == 400


def test_render_runs_in_background_and_blocks_edits(env):
    client, video, run, mp = env
    import threading
    gate = threading.Event()
    mp.setattr(se, "rerender", lambda r, **k: gate.wait(5))
    assert client.post("/videos/1/scenes/render").json() == {"started": True}
    assert client.post("/videos/1/scenes/render").status_code == 409
    assert client.post("/videos/1/scenes/delete", json={"number": 1}).status_code == 409
    gate.set()
    for _ in range(50):
        if not R._RUNNING:
            break
        threading.Event().wait(0.05)
    assert json.loads((run / R.JOB_FILE).read_text(encoding="utf-8"))["state"] == "done"
