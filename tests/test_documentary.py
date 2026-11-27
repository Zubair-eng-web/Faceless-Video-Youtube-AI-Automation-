import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.documentary_routes import register_documentary_routes
from app.services import documentary as dc


def test_templates_listed():
    keys = [t["key"] for t in dc.list_templates()]
    assert keys == ["history", "science", "tech", "biography"]


def test_normalize_default_and_unknown():
    assert dc.normalize_template(None) == "science"
    assert dc.normalize_template(" History ") == "history"
    with pytest.raises(ValueError):
        dc.normalize_template("cooking")


def test_style_for_has_no_invented_quotes_rule():
    s = dc.style_for("biography", name="Lives")
    assert s.name == "Lives"
    assert "invent" in s.tone.lower()


def test_build_sources_missing(tmp_path):
    d = dc.build_sources(tmp_path)
    assert d["available"] is False


def test_build_and_save_sources(tmp_path):
    (tmp_path / "long_research.json").write_text(json.dumps({
        "topic": "x", "grounded": True, "sources": ["NASA - https://nasa.gov", "BBC - https://bbc.com"],
        "chapters": [{"index": 1, "facts": [{"fact": "A", "source": "NASA"}, {"fact": "B", "source": ""}]}],
        "warnings": []}), encoding="utf-8")
    d = dc.save_sources(tmp_path)
    assert d["available"] and d["grounded"]
    assert d["publishers"] == ["NASA"]
    assert "Sources:" in d["text"]
    assert (tmp_path / dc.SOURCES_FILE).is_file()


def test_templates_route(tmp_path):
    app = FastAPI()
    register_documentary_routes(app, str(tmp_path / "t.db"), runner=lambda **k: None, lock=__import__("threading").Lock(),
                                output_dir=tmp_path)
    r = TestClient(app).get("/documentary/templates")
    assert r.status_code == 200 and len(r.json()) == 4


def test_generate_bad_template_422(tmp_path):
    app = FastAPI()
    register_documentary_routes(app, str(tmp_path / "t.db"), runner=lambda **k: None, lock=__import__("threading").Lock(),
                                output_dir=tmp_path)
    r = TestClient(app).post("/documentary/generate", json={"topic": "Roman Empire", "template": "cooking"})
    assert r.status_code == 422