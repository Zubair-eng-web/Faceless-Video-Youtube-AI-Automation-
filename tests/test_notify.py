from types import SimpleNamespace as NS

from app.services import notify as n


class Fake:
    def __init__(self, code=200):
        self.code, self.sent = code, []

    def post(self, url, json=None, timeout=None):
        self.sent.append((url, json))
        return NS(status_code=self.code)


def test_not_configured_sends_nothing(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    f = Fake()
    assert n.notify("x", client=f) is False and f.sent == []


def test_sends_and_cooldown(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    n._last.clear()
    f = Fake()
    assert n.notify("hello", key="k", client=f) is True
    assert n.notify("hello", key="k", client=f) is False
    assert len(f.sent) == 1 and "botT/sendMessage" in f.sent[0][0] and f.sent[0][1]["chat_id"] == "1"


def test_failure_is_silent(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")

    class Boom:
        def post(self, *a, **k):
            raise RuntimeError("net")

    assert n.notify("x", client=Boom()) is False
    assert n.notify("x", client=Fake(500)) is False
