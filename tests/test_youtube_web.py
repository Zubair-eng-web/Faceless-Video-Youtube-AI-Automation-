import json

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import auth, youtube_oauth_routes as routes
from app.services import token_crypto as tc, youtube_web as yw
from app.services.youtube import YouTubeAuthError, load_credentials


class FakeCreds:
    def __init__(self, rt="rt"):
        self.refresh_token = rt

    def to_json(self):
        return json.dumps({"refresh_token": self.refresh_token, "token": "t"})


class FakeFlow:
    rt = "rt"

    def __init__(self, verifier):
        self.code_verifier = verifier or "V1"
        self.credentials = FakeCreds(self.rt)
        self.fetched = None

    def authorization_url(self, **kw):
        return "https://accounts.google.com/o/oauth2/auth?state=" + kw["state"], kw["state"]

    def fetch_token(self, code):
        self.fetched = code


def factory(secret, scopes, redirect, verifier):
    return FakeFlow(verifier)


@pytest.fixture
def secret(tmp_path):
    p = tmp_path / "cs.json"
    p.write_text("{}")
    return p


def go(tmp_path, secret, uid="u1"):
    pend = tmp_path / "p.json"
    url = yw.start(5, uid, path=pend, secret=secret, redirect="http://x/cb", factory=factory)
    state = url.split("state=")[1]
    return pend, state


def test_start_saves_state(tmp_path, secret):
    pend, state = go(tmp_path, secret)
    e = json.loads(pend.read_text())[state]
    assert e["channel_id"] == 5 and e["user_id"] == "u1" and e["v"] == "V1"


def test_start_needs_client_secret(tmp_path):
    with pytest.raises(YouTubeAuthError):
        yw.start(1, path=tmp_path / "p.json", secret=tmp_path / "nope.json", redirect="x", factory=factory)


def test_finish_saves_encrypted_token_for_right_channel(tmp_path, secret):
    pend, state = go(tmp_path, secret)
    key = Fernet.generate_key().decode()
    cid = yw.finish("CODE", state, path=pend, tokens_dir=tmp_path, secret=secret,
                    redirect="http://x/cb", factory=factory, key=key)
    assert cid == 5
    f = tmp_path / "youtube_5.json"
    assert tc.is_encrypted(f.read_text())
    assert tc.encrypted_info(f, key=key)["refresh_token"] == "rt"


def test_state_single_use_unknown_and_expired(tmp_path, secret):
    pend, state = go(tmp_path, secret)
    kw = dict(path=pend, tokens_dir=tmp_path, secret=secret, redirect="r", factory=factory)
    yw.finish("c", state, **kw)
    with pytest.raises(YouTubeAuthError):
        yw.finish("c", state, **kw)
    with pytest.raises(YouTubeAuthError):
        yw.finish("c", "nope", **kw)
    pend2 = tmp_path / "p2.json"
    url = yw.start(1, path=pend2, secret=secret, redirect="r", factory=factory, clock=lambda: 1000)
    with pytest.raises(YouTubeAuthError):
        yw.finish("c", url.split("state=")[1], path=pend2, tokens_dir=tmp_path, secret=secret,
                  redirect="r", factory=factory, clock=lambda: 1000 + yw.TTL + 5)


def test_no_refresh_token_is_error(tmp_path, secret, monkeypatch):
    pend, state = go(tmp_path, secret)
    monkeypatch.setattr(FakeFlow, "rt", "")
    with pytest.raises(YouTubeAuthError):
        yw.finish("c", state, path=pend, tokens_dir=tmp_path, secret=secret, redirect="r", factory=factory)
    assert not (tmp_path / "youtube_5.json").exists()


def test_load_credentials_reads_encrypted_token(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode()
    tc.save_token(tmp_path / "youtube_7.json", json.dumps({"refresh_token": "rt"}), key=key)
    monkeypatch.setattr(tc, "get_key", lambda: key)

    class Creds:
        valid = True

        @classmethod
        def from_authorized_user_info(cls, info, scopes):
            c = cls()
            c.info = info
            return c

    creds = load_credentials(7, tokens_dir=tmp_path, credentials_cls=Creds)
    assert creds.info["refresh_token"] == "rt"


class FakeWeb:
    def __init__(self):
        self.finished = None

    def start(self, channel_id, user_id=None):
        return f"https://google/auth?c={channel_id}&u={user_id}"

    def finish(self, code, state):
        if state == "bad":
            raise YouTubeAuthError("x")
        self.finished = (code, state)


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(routes.db, "get_channel", lambda p, i: {"id": i} if i == 1 else None)
    app = FastAPI()
    web = FakeWeb()
    routes.install_youtube_oauth(app, "x.db", web=web, tokens_dir=tmp_path)
    auth.install_auth(app, token="svc", verifier=None)
    c = TestClient(app, follow_redirects=False)
    c.web = web
    return c


H = {"X-API-Key": "svc"}


def test_connect_needs_login(client):
    assert client.post("/channels/1/youtube/connect").status_code == 401


def test_connect_returns_url_for_own_channel(client):
    r = client.post("/channels/1/youtube/connect", headers=H)
    assert r.status_code == 200 and "c=1" in r.json()["url"]


def test_connect_other_channel_404(client):
    assert client.post("/channels/2/youtube/connect", headers=H).status_code == 404


def test_status(client):
    assert client.get("/channels/1/youtube/status", headers=H).json() == {"connected": False}


def test_callback_is_public_and_redirects(client):
    r = client.get("/youtube/oauth/callback?code=c&state=s")
    assert r.status_code in (302, 307) and r.headers["location"].endswith("/?yt=ok")
    assert client.web.finished == ("c", "s")
    bad = client.get("/youtube/oauth/callback?code=c&state=bad")
    assert bad.headers["location"].endswith("/?yt=error")
    assert client.get("/youtube/oauth/callback?error=access_denied").headers["location"].endswith("/?yt=error")
