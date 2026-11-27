import hashlib
import base64
from urllib.parse import parse_qs, urlparse

import pytest

from app.services import oauth_google as g
from app.services.supabase_auth import AuthError, SupabaseAuth

OK = {"access_token": "a", "refresh_token": "r", "expires_in": 3600,
      "user": {"id": "u1", "email": "e@x.com"}}


def make(calls, status=200, body=None):
    def http(method, url, headers, json, params):
        calls.append((method, url, json, params))
        return status, (OK if body is None else body)
    return SupabaseAuth("https://p.supabase.co", "anon", http=http)


def test_start_url_and_pkce(tmp_path):
    p = tmp_path / "p.json"
    auth = make([])
    url = g.start_google(auth, "http://localhost:8501", path=p)
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://p.supabase.co/auth/v1/authorize?")
    assert q["provider"] == ["google"] and q["code_challenge_method"] == ["s256"]
    redirect = urlparse(q["redirect_to"][0])
    assert redirect.scheme == "http" and redirect.netloc == "localhost:8501" and redirect.path == "/"
    state = parse_qs(redirect.query)["s"][0]
    verifier = g._load(p)[state]["v"]
    want = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert q["code_challenge"] == [want]


def test_google_callback_surfaces_provider_error(monkeypatch):
    from dashboard import auth_ui

    params = {"error": "access_denied", "error_description": "Sign-in was cancelled"}
    messages = []
    monkeypatch.setattr(auth_ui.st, "query_params", params)
    monkeypatch.setattr(auth_ui.st, "error", messages.append)

    assert auth_ui._google_callback(None) is None
    assert params == {}
    assert messages == ["Google login nahi ho saka: Sign-in was cancelled"]


def test_finish_ok_and_single_use(tmp_path):
    p = tmp_path / "p.json"
    calls = []
    auth = make(calls)
    url = g.start_google(auth, "http://localhost:8501", path=p)
    q = parse_qs(urlparse(url).query)
    state = parse_qs(urlparse(q["redirect_to"][0]).query)["s"][0]
    s = g.finish_google(auth, "CODE", state, path=p)
    assert s["email"] == "e@x.com" and s["access_token"] == "a"
    m, u, body, params = calls[0]
    assert params == {"grant_type": "pkce"} and body["auth_code"] == "CODE" and body["code_verifier"]
    with pytest.raises(AuthError):
        g.finish_google(auth, "CODE", state, path=p)


def test_unknown_state(tmp_path):
    with pytest.raises(AuthError):
        g.finish_google(make([]), "x", "nope", path=tmp_path / "p.json")


def test_expired_state(tmp_path):
    p = tmp_path / "p.json"
    auth = make([])
    url = g.start_google(auth, "http://localhost:8501", path=p, clock=lambda: 1000)
    q = parse_qs(urlparse(url).query)
    state = parse_qs(urlparse(q["redirect_to"][0]).query)["s"][0]
    with pytest.raises(AuthError):
        g.finish_google(auth, "c", state, path=p, clock=lambda: 1000 + g.TTL + 5)


def test_server_error(tmp_path):
    p = tmp_path / "p.json"
    auth = make([], status=400, body={"error_description": "bad code"})
    url = g.start_google(auth, "http://localhost:8501", path=p)
    q = parse_qs(urlparse(url).query)
    state = parse_qs(urlparse(q["redirect_to"][0]).query)["s"][0]
    with pytest.raises(AuthError):
        g.finish_google(auth, "c", state, path=p)
