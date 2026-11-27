from types import SimpleNamespace as NS

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.chat_routes import register_chat_routes
from app.services import chat_assistant as ca
from app.services.gemini_client import GeminiError
from dashboard.api_client import ApiClient


class FakeGemini:
    def __init__(self, reply):
        self.reply = reply
        self.seen = None

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.seen = (prompt, schema, system)
        return self.reply


def test_prompt_keeps_last_turns_only():
    hist = [{"role": "user", "content": f"m{i}"} for i in range(20)]
    p = ca.build_prompt("hello", hist)
    assert "m19" in p and "m0" not in p and p.rstrip().endswith("Reply to the last User message.")


def test_clean_fixes_suggestions():
    r = ca.ChatReply(reply=" hi ", suggestions=[
        ca.Suggestion(topic="  Black   holes ", kind="LONG", minutes=99),
        ca.Suggestion(topic="", kind="short"),
        ca.Suggestion(topic="Mars", kind="weird", minutes=1)])
    out = ca.clean(r)
    assert out.reply == "hi" and len(out.suggestions) == 2
    assert (out.suggestions[0].topic, out.suggestions[0].kind, out.suggestions[0].minutes) == ("Black holes", "long", 20)
    assert out.suggestions[1].kind == "short" and out.suggestions[1].minutes == 3


def test_chat_empty_message_rejected():
    with pytest.raises(ValueError):
        ca.chat(FakeGemini(None), "  ")


def test_chat_uses_system_prompt():
    g = FakeGemini(ca.ChatReply(reply="ok"))
    assert ca.chat(g, "ideas?").reply == "ok"
    assert "faceless" in g.seen[2].lower()


def make_app(factory):
    app = FastAPI()
    register_chat_routes(app, factory)
    return TestClient(app)


def test_route_ok():
    c = make_app(lambda: FakeGemini(ca.ChatReply(reply="hi", suggestions=[ca.Suggestion(topic="Moon")])))
    r = c.post("/chat", json={"message": "ideas", "history": [{"role": "user", "content": "x"}]})
    assert r.status_code == 200 and r.json()["suggestions"][0]["topic"] == "Moon"


def test_route_empty_message_422():
    assert make_app(lambda: FakeGemini(None)).post("/chat", json={"message": ""}).status_code == 422


def test_route_gemini_error_502():
    def boom():
        raise GeminiError("key nahi")
    r = make_app(boom).post("/chat", json={"message": "hi"})
    assert r.status_code == 502 and "key" in r.json()["detail"]


class Resp:
    status_code = 200
    content = b""

    def json(self):
        return {"reply": "x", "suggestions": []}


class Fake:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return Resp()


def test_client_chat_posts():
    f = Fake()
    assert ApiClient("http://x", client=f, token="").chat("hi", [{"role": "user", "content": "a"}])["reply"] == "x"
    m, url, kw = f.calls[0]
    assert m == "POST" and url.endswith("/chat") and kw["json"]["message"] == "hi"


def test_history_for_api():
    from dashboard.chat_page import history_for_api
    assert history_for_api([{"role": "user", "content": "a", "suggestions": [1]}]) == [{"role": "user", "content": "a"}]
