from dashboard import create_page as cp


class Resp:
    def __init__(self, d):
        self.d = d

    def json(self):
        return self.d


class Fake:
    def __init__(self):
        self.calls = []

    def _request(self, method, path, **kw):
        self.calls.append((method, path, kw))
        return Resp({"id": 5})

    def generate(self, **kw):
        self.calls.append(("generate", kw))
        return {"id": 6}


def test_validate_rules():
    assert cp.validate("long", "ab", "") is not None
    assert cp.validate("long", "black holes", "") is None
    assert cp.validate("short", "", "") is not None
    assert cp.validate("short", "", "space") is None
    assert cp.validate("short", "x", "") is None


def test_long_submit_uses_long_endpoint():
    f = Fake()
    r = cp.submit(f, "long", " Moon ", 2, "English", 40, 8)
    assert r["id"] == 5
    m, path, kw = f.calls[0]
    assert (m, path) == ("POST", "/long/generate")
    assert kw["json"]["topic"] == "Moon" and kw["json"]["minutes"] == 8 and kw["json"]["channel_id"] == 2


def test_short_submit_uses_generate():
    f = Fake()
    assert cp.submit(f, "short", "", None, "Urdu", 30, 10, niche="space")["id"] == 6
    name, kw = f.calls[0]
    assert name == "generate" and kw["topic"] is None and kw["niche"] == "space" and kw["seconds"] == 30
