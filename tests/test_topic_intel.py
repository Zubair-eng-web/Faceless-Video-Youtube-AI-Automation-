import sqlite3
from types import SimpleNamespace
from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core import db
from app.services import topic_intel as ti
from app.services import thumb_check as tc
from app.api.intel_routes import register_intel_routes


def test_score_prefers_trend_and_penalizes_duplicates():
    fresh = ti.score_topic("Why Mars looks red", ["Why Mars Looks Red And Dusty"], [])
    dup = ti.score_topic("Why Mars looks red", ["Why Mars Looks Red And Dusty"], ["Why Mars looks red"])
    none = ti.score_topic("Why Mars looks red", [], [])
    assert fresh["score"] > dup["score"] and fresh["score"] > none["score"]
    assert none["trend_data"] is False and 0 <= dup["score"] <= 100


def test_empty_title():
    assert ti.score_topic("", [], [])["score"] == 0


class FakeClient:
    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        return schema(titles=["Why Mars is red", "why mars is red", "x" * 90, ""])


def test_title_suggestions_dedupe_and_flags():
    out = ti.title_suggestions("Mars", FakeClient())
    assert len(out) == 2 and out[0]["ok"] is True and out[1]["ok"] is False


def test_run_research_saves_and_survives_trend_failure(tmp_path):
    p = tmp_path / "r.db"
    ti.init_research(p)

    def boom(n, l):
        raise RuntimeError("no youtube")
    sug = lambda niche, client, count=5, language="English", **k: [SimpleNamespace(title="Moon facts"), SimpleNamespace(title="Mars dust")]
    r = ti.run_research(p, "space", "English", None, ["Moon facts"], trend_fn=boom, suggest_fn=sug)
    assert r["trends_found"] == 0 and len(r["items"]) == 2
    assert len(ti.list_items(p)) == 2
    assert r["items"][0]["topic"] == "Mars dust"  # duplicate wala neeche


def make_img(path, size, color):
    Image.new("RGB", size, color).save(path)


def test_thumbnail_checks(tmp_path):
    good = tmp_path / "g.jpg"
    img = Image.new("RGB", (1280, 720), (10, 10, 10))
    img.paste((240, 240, 240), (0, 0, 640, 720))
    img.save(good)
    assert tc.check_thumbnail(good, "Short text")["score"] == 100
    flat = tmp_path / "f.jpg"
    make_img(flat, (1280, 720), (120, 120, 120))
    codes = [i["code"] for i in tc.check_thumbnail(flat)["issues"]]
    assert "low_contrast" in codes
    odd = tmp_path / "o.png"
    make_img(odd, (500, 500), (0, 0, 0))
    codes = [i["code"] for i in tc.check_thumbnail(odd, "one two three four five six seven")["issues"]]
    assert "aspect_ratio" in codes and "text_long" in codes and "brightness" in codes
    assert tc.check_thumbnail(tmp_path / "none.jpg")["issues"][0]["code"] == "missing"
    bad = tmp_path / "b.jpg"
    bad.write_bytes(b"not an image")
    assert tc.check_thumbnail(bad)["issues"][0]["code"] == "unreadable"


def test_routes(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    app = FastAPI()
    sug = lambda niche, client, count=5, language="English", **k: [SimpleNamespace(title="Black holes explained")]
    register_intel_routes(app, p, client_factory=lambda: FakeClient(), trend_fn=lambda n, l: ["Black holes"], suggest_fn=sug)
    c = TestClient(app)
    r = c.post("/research/run", json={"niche": "space"}).json()
    assert r["trends_found"] == 1 and r["items"][0]["trend_data"] is True
    assert len(c.get("/research").json()["items"]) == 1
    assert len(c.post("/research/titles", json={"topic": "Mars"}).json()["titles"]) == 2
    assert c.post("/research/run", json={"niche": "x"}).status_code == 422
    vid = db.create_job(p, None, "Moon", "English")
    assert c.get(f"/videos/{vid}/thumbnail/check").status_code == 404
    img = tmp_path / "t.jpg"
    im = Image.new("RGB", (1280, 720), (0, 0, 0))
    im.paste((255, 255, 255), (0, 0, 600, 720))
    im.save(img)
    con = sqlite3.connect(p)
    con.execute("UPDATE videos SET thumbnail_path=? WHERE id=?", (str(img), vid))
    con.commit()
    con.close()
    assert c.get(f"/videos/{vid}/thumbnail/check").json()["score"] == 100
    assert c.get(f"/videos/{vid}/thumbnail/ab").status_code == 200
    assert c.get("/videos/999/thumbnail/check").status_code == 404