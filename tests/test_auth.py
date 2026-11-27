from fastapi.testclient import TestClient

from app.api.main import create_app
from dashboard.api_client import ApiClient


def make(tmp_path, token):
    return TestClient(create_app(db_path=tmp_path / "t.db", auto_publish=False,
                                 auto_produce=False, api_token=token))


def test_no_token_blocked(tmp_path):
    assert make(tmp_path, "secret").get("/stats").status_code == 401


def test_health_is_public(tmp_path):
    assert make(tmp_path, "secret").get("/health").status_code == 200


def test_x_api_key_works(tmp_path):
    assert make(tmp_path, "secret").get("/stats", headers={"X-API-Key": "secret"}).status_code == 200


def test_bearer_works(tmp_path):
    r = make(tmp_path, "secret").get("/stats", headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200


def test_wrong_token_blocked(tmp_path):
    assert make(tmp_path, "secret").get("/stats", headers={"X-API-Key": "nope"}).status_code == 401


def test_query_token_not_allowed_on_normal_routes(tmp_path):
    assert make(tmp_path, "secret").get("/stats?token=secret").status_code == 401


def test_query_token_allowed_for_file(tmp_path):
    r = make(tmp_path, "secret").get("/videos/1/file?token=secret")
    assert r.status_code == 404  # auth pass, video maujood nahi


def test_blank_token_disables_login(tmp_path):
    assert make(tmp_path, "").get("/stats").status_code == 200


class FakeResp:
    status_code = 200
    content = b""

    def json(self):
        return {}


class FakeClient:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kw):
        self.calls.append(kw)
        return FakeResp()


def test_client_sends_token_header():
    fake = FakeClient()
    ApiClient("http://x", client=fake, token="abc").stats()
    assert fake.calls[0]["headers"]["X-API-Key"] == "abc"


def test_client_video_url_has_token():
    assert ApiClient("http://x", client=FakeClient(), token="abc").video_url(3).endswith("/videos/3/file?token=abc")


def test_client_without_token_unchanged():
    fake = FakeClient()
    c = ApiClient("http://x", client=fake, token="")
    c.stats()
    assert "headers" not in fake.calls[0]
    assert c.video_url(3) == "http://x/videos/3/file"
