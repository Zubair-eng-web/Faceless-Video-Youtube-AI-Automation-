from fastapi.testclient import TestClient

from app.api import auth as au
from app.api.main import create_app
from dashboard.api_client import ApiClient

USER = {"id": "u1", "email": "a@x.com", "email_confirmed_at": "1"}


def http(url, headers):
    return (200, USER) if headers["Authorization"].endswith("good") else (401, {})


def make(tmp_path):
    v = au.SupabaseVerifier("https://p.supabase.co", "anon", http=http)
    return TestClient(create_app(db_path=tmp_path / "t.db", auto_publish=False, auto_produce=False,
                                 api_token="", auth_verifier=v))


def test_login_token_allowed_in_query_for_file_routes(tmp_path):
    c = make(tmp_path)
    assert c.get("/videos/1/file?token=good").status_code == 404  # auth pass, video nahi
    assert c.get("/videos/1/download?token=bad").status_code == 401


def test_login_token_not_allowed_in_query_elsewhere(tmp_path):
    assert make(tmp_path).get("/stats?token=good").status_code == 401


class Resp:
    status_code = 200
    content = b""

    def json(self):
        return {}


class Fake:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kw):
        self.calls.append(kw)
        return Resp()


def test_client_bearer_header_and_links():
    f = Fake()
    c = ApiClient("http://x", client=f, token="", bearer="jwt")
    c.stats()
    h = f.calls[0]["headers"]
    assert h["Authorization"] == "Bearer jwt" and "X-API-Key" not in h
    assert c.video_url(2).endswith("/videos/2/file?token=jwt")
    assert c.download_url(2).endswith("/videos/2/download?token=jwt")


def test_client_without_bearer_unchanged():
    f = Fake()
    ApiClient("http://x", client=f, token="").stats()
    assert "headers" not in f.calls[0]
