import inspect
import pathlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.shayari_routes import register_shayari_routes
from app.core import db
from app.services import compliance
from app.services import shayari_core as core
from app.services import shayari_text as text_mod
from app.services.quality import check_video

ROOT = pathlib.Path(__file__).resolve().parents[1]
OLD_FILES = ["app/pipeline.py", "app/services/video_editor.py", "app/services/tts.py",
             "app/services/thumbnail.py", "app/agents/seo_agent.py", "app/services/short_clips.py",
             "app/services/long_pipeline.py"]


def _client(tmp_path):
    path = tmp_path / "t.db"
    db.init_db(path)
    app = FastAPI()
    register_shayari_routes(app, path, runner=lambda **k: None)
    return TestClient(app)


def test_every_shayari_route_is_403_when_flag_off(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "false")
    c = _client(tmp_path)
    body = {"text": "a b c", "rights": {}}
    assert c.post("/shayari/analyze", json=body).status_code == 403
    assert c.post("/shayari/generate", json=body).status_code == 403
    assert c.get("/shayari/1/checklist").status_code == 403
    assert c.post("/shayari/1/checklist/final_watch", json={"done": True}).status_code == 403


def test_poem_without_rights_cannot_proceed():
    poem = text_mod.build_poem("The night is quiet\nMy heart is low", "English", {})
    with pytest.raises(core.ShayariError):
        text_mod.assert_ready(poem)


def test_old_pipelines_do_not_import_shayari():
    for rel in OLD_FILES:
        f = ROOT / rel
        if f.is_file():
            assert "shayari" not in f.read_text(encoding="utf-8-sig").lower(), rel


def test_quality_default_caption_mode_is_words():
    assert inspect.signature(check_video).parameters["caption_mode"].default == "words"


def test_compliance_skips_checklist_for_normal_video(tmp_path):
    run = tmp_path / "r"
    run.mkdir()
    rep = compliance.check_compliance(tmp_path / "t.db", {"id": None, "run_dir": str(run), "seo_json": None},
                                      music_dir=tmp_path / "nomusic")
    assert not any("manual tick" in b for b in rep["blocking"])


def test_main_registers_shayari_routes():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert "register_shayari_routes" in src and "register_long_routes" in src