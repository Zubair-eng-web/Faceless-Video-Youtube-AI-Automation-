"""Step 115k: Shayari AI Draft API routes (fake Gemini aur fake TTS)."""
import base64

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import shayari_routes as sr
from app.services import shayari_core as core
from app.services import shayari_draft as sd
from app.services import shayari_pronounce as pron

LINES = ["dil ki baat kahi nahi jati", "raat bhi ab kati nahi jati",
         "chand bhi chup hai aaj ki raat", "neend bhi ab aati nahi jati"]


class FakeClient:
    def __init__(self, lines=LINES):
        self.lines = lines
        self.calls = 0

    def generate_json(self, prompt, schema, system=None, temperature=None):
        self.calls += 1
        return schema(title="Test", lines=self.lines)


def make(tmp_path, monkeypatch, enabled=True, client=None, synth=None):
    if enabled:
        monkeypatch.setattr(core, "require_enabled", lambda: None)
    else:
        def off():
            raise core.ShayariDisabledError("Shayari band hai")
        monkeypatch.setattr(core, "require_enabled", off)
    monkeypatch.setattr(sd, "DRAFTS_DIR", str(tmp_path / "drafts"))
    app = FastAPI()
    sr.register_shayari_routes(app, str(tmp_path / "app.db"), draft_client=client, synth=synth,
                               preview_path=str(tmp_path / "p.mp3"))
    return TestClient(app)


def test_disabled_flag_blocks(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, enabled=False, client=FakeClient())
    assert c.post("/shayari/draft", json={"topic": "raat"}).status_code == 403
    assert c.get("/shayari/drafts").status_code == 403
    assert c.post("/shayari/rhyme", json={"text": "a\nb"}).status_code == 403


def test_draft_is_ai_generated(tmp_path, monkeypatch):
    fake = FakeClient()
    c = make(tmp_path, monkeypatch, client=fake)
    r = c.post("/shayari/draft", json={"topic": "raat", "language": "English", "couplets": 2})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["origin"] == "ai_generated" and d["original_declared"] is False
    assert len(d["lines"]) == 4 and fake.calls == 1


def test_draft_validation(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, client=FakeClient())
    assert c.post("/shayari/draft", json={"topic": "raat", "couplets": 0}).status_code == 422
    assert c.post("/shayari/draft", json={"topic": "raat", "language": "Sindhi"}).status_code == 422
    assert c.post("/shayari/draft", json={"topic": ""}).status_code == 422


def test_save_list_open_cannot_spoof_origin(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, client=FakeClient())
    d = c.post("/shayari/draft", json={"topic": "raat", "language": "English", "couplets": 2}).json()
    d["origin"] = "original"
    d["original_declared"] = True
    r = c.post("/shayari/drafts", json={"draft": d, "text": d["text"] + "\nnayi line"})
    assert r.status_code == 200, r.text
    assert r.json()["edited"] is True
    names = [x["name"] for x in c.get("/shayari/drafts").json()]
    assert r.json()["name"] in names
    got = c.get("/shayari/drafts/" + r.json()["name"]).json()
    assert got["origin"] == "ai_generated" and got["original_declared"] is False
    assert got["lines"][-1] == "nayi line"


def test_open_bad_name_404(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, client=FakeClient())
    assert c.get("/shayari/drafts/bad.json").status_code == 404
    assert c.get("/shayari/drafts/20260101_000000_00.json").status_code == 404


def test_rhyme_route(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    r = c.post("/shayari/rhyme", json={"text": "\n".join(LINES), "mode": "ghazal"})
    assert r.status_code == 200 and r.json()["radeef"]
    assert c.post("/shayari/rhyme", json={"text": "a\nb", "mode": "xyz"}).status_code == 422


def test_pronounce_audio_base64(tmp_path, monkeypatch):
    monkeypatch.setattr(pron, "apply", lambda text, language, rules=None: text)

    def fake_synth(text, voice, out):
        with open(out, "wb") as fh:
            fh.write(b"ID3test")

    c = make(tmp_path, monkeypatch, synth=fake_synth)
    r = c.post("/shayari/pronounce/audio", json={"text": "salam", "language": "Urdu"})
    assert r.status_code == 200, r.text
    assert base64.b64decode(r.json()["audio_b64"]) == b"ID3test"
    assert c.post("/shayari/pronounce/audio", json={"text": "salam", "language": "Sindhi"}).status_code == 422
    assert c.post("/shayari/pronounce", json={"text": "salam", "language": "Urdu"}).json()["changed"] is False