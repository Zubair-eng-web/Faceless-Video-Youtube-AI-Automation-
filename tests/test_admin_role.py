"""Step 61: admin / user role ke API-level tests (auth.py + isolation.py)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import auth, isolation
from app.api.auth import AuthUnavailable, EmailNotVerified, SupabaseVerifier

USERS = {
    "ujwt": {"id": "u1", "email": "user@x.com", "role": "user"},
    "ajwt": {"id": "a1", "email": "admin@x.com", "role": "admin"},
}


class FakeVerifier:
    def verify(self, jwt):
        if jwt == "unverified":
            raise EmailNotVerified("Pehle apni email verify karein")
        if jwt == "down":
            raise AuthUnavailable("down")
        return USERS.get(jwt)


@pytest.fixture
def client(monkeypatch):
    # sirf video 1 aur channel 1 user ke hain
    monkeypatch.setattr(isolation.db, "get_video", lambda p, i: {"id": i} if i == 1 else None)
    monkeypatch.setattr(isolation.db, "get_channel", lambda p, i: {"id": i} if i == 1 else None)
    monkeypatch.setattr(isolation.db_users, "ensure_user", lambda p, u: None)
    app = FastAPI()

    @app.get("/settings/app")
    def settings_app():
        return {"ok": True}

    @app.get("/videos/{vid}")
    def video(vid: int):
        return {"id": vid}

    @app.get("/channels/{cid}")
    def channel(cid: int):
        return {"id": cid}

    isolation.install_isolation(app, "unused.db")   # pehle isolation
    auth.install_auth(app, token="svc-token", verifier=FakeVerifier())  # phir auth (bahar wala)
    return TestClient(app)


def h(jwt):
    return {"Authorization": f"Bearer {jwt}"}


def test_no_login_is_401(client):
    assert client.get("/videos/1").status_code == 401


def test_bad_token_is_401(client):
    assert client.get("/videos/1", headers=h("zzz")).status_code == 401


def test_unverified_email_is_403(client):
    assert client.get("/videos/1", headers=h("unverified")).status_code == 403


def test_auth_down_is_503(client):
    assert client.get("/videos/1", headers=h("down")).status_code == 503


def test_user_blocked_from_settings(client):
    assert client.get("/settings/app", headers=h("ujwt")).status_code == 403


def test_admin_and_service_can_use_settings(client):
    assert client.get("/settings/app", headers=h("ajwt")).status_code == 200
    assert client.get("/settings/app", headers={"X-API-Key": "svc-token"}).status_code == 200


def test_user_sees_only_own_video_and_channel(client):
    assert client.get("/videos/1", headers=h("ujwt")).status_code == 200
    assert client.get("/videos/2", headers=h("ujwt")).status_code == 404
    assert client.get("/channels/1", headers=h("ujwt")).status_code == 200
    assert client.get("/channels/2", headers=h("ujwt")).status_code == 404


def test_admin_not_filtered(client):
    assert client.get("/videos/2", headers=h("ajwt")).status_code == 200
    assert client.get("/channels/2", headers=h("ajwt")).status_code == 200


def test_me_reports_role(client):
    assert client.get("/auth/me", headers=h("ajwt")).json()["user"]["role"] == "admin"
    assert client.get("/auth/me", headers=h("ujwt")).json()["user"]["role"] == "user"


def test_health_is_public(client):
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    auth.install_auth(app, token="t", verifier=FakeVerifier())
    assert TestClient(app).get("/health").status_code == 200


def _http(email, confirmed=True):
    def http(url, headers):
        data = {"id": "id1", "email": email}
        if confirmed:
            data["email_confirmed_at"] = "2026-01-01"
        return 200, data
    return http


def test_verifier_admin_email_gets_admin_role():
    v = SupabaseVerifier("https://p.supabase.co", "anon", admin_emails=["Admin@X.com"], http=_http("admin@x.com"))
    assert v.verify("t")["role"] == "admin"


def test_verifier_normal_email_is_user():
    v = SupabaseVerifier("https://p.supabase.co", "anon", admin_emails=["admin@x.com"], http=_http("bob@x.com"))
    assert v.verify("t")["role"] == "user"


def test_verifier_unconfirmed_email_raises():
    v = SupabaseVerifier("https://p.supabase.co", "anon", http=_http("bob@x.com", confirmed=False))
    with pytest.raises(EmailNotVerified):
        v.verify("t")


def test_verifier_rejects_401():
    v = SupabaseVerifier("https://p.supabase.co", "anon", http=lambda u, h: (401, {}))
    assert v.verify("t") is None
