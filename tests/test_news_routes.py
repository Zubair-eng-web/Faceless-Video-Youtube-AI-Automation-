import threading

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.news_routes import register_news_routes
from app.core import db
from app.services import news_core as nc
from app.services import news_gen as ng
from app.services import news_pipeline as npl
from tests import news_fakes as nf
from tests.test_news_gen import FakeClient, gs


def make_app(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    app = FastAPI()
    register_news_routes(app, path, runner=lambda run_dir, **kw: npl.run_news_from_dir(run_dir, deps=nf.deps(), log=lambda m: None),
                         lock=threading.Lock(), output_dir=tmp_path,
                         client_factory=lambda: FakeClient([gs()]))
    return TestClient(app)


def test_script_needs_fictional_ack(tmp_path):
    c = make_app(tmp_path)
    assert c.post("/news/script", json={"topic": "t", "format": "talk_show"}).status_code == 422
    r = c.post("/news/script", json={"topic": "t", "format": "talk_show", "fictional_ack": True})
    assert r.status_code == 200 and r.json()["errors"] == [] and "script" in r.json()


def test_factual_without_sources_is_422(tmp_path):
    c = make_app(tmp_path)
    r = c.post("/news/script", json={"topic": "t", "mode": "factual"})
    assert r.status_code == 422


def test_start_requires_approval(tmp_path):
    c = make_app(tmp_path)
    s = nc.to_dict(nf.make_script())
    assert c.post("/news/start", json={"script": s}).status_code == 409


def test_start_rejects_real_person(tmp_path):
    c = make_app(tmp_path)
    s = nc.to_dict(nf.make_script())
    s["speakers"][0]["is_real_person"] = True
    assert c.post("/news/start", json={"script": s, "approved": True}).status_code == 422


def test_full_flow(tmp_path):
    c = make_app(tmp_path)
    s = nc.to_dict(nf.make_script())
    r = c.post("/news/start", json={"script": s, "approved": True})
    assert r.status_code == 202
    vid = r.json()["id"]
    d = c.get("/videos/%d/news" % vid).json()
    assert d["status"] == "ready" and d["voice"]["duration"] == 8.0
    assert d["script"]["title"] == "Kalpanik Khabarnama"
    assert c.get("/videos/9999/news").status_code == 404