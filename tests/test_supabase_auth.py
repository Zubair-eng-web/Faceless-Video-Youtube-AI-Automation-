from fastapi.testclient import TestClient

from app.api import auth as au
from app.api.main import create_app

USER = {"id": "u1", "email": "a@x.com", "email_confirmed_at": "2026-01-01"}


def fake_http(table, calls=None):
    def http(url, headers):
        if calls is not None:
            calls.append(url)
        r = table.get(headers["Authorization"].split(" ", 1)[1])
        if r is None:
            return 401, {}
        if r == "down":
            raise au.AuthUnavailable("band")
        return 200, r
    return http


def verifier(table, admins=(), calls=None):
    return au.SupabaseVerifier("https://p.supabase.co", "anon", admin_emails=admins, http=fake_http(table, calls))


def make(tmp_path, token="", v=None):
    return TestClient(create_app(db_path=tmp_path / "t.db", auto_publish=False, auto_produce=False,
                                 api_token=token, auth_verifier=v))


def bearer(t):
    return {"Authorization": f"Bearer {t}"}


def test_valid_jwt_allowed_and_identified(tmp_path):
    c = make(tmp_path, "", verifier({"good": USER}))
    assert c.get("/stats", headers=bearer("good")).status_code == 200
    me = c.get("/auth/me", headers=bearer("good")).json()
    assert me["user"] == {"id": "u1", "email": "a@x.com", "role": "user"}


def test_invalid_jwt_401(tmp_path):
    assert make(tmp_path, "", verifier({})).get("/stats", headers=bearer("bad")).status_code == 401


def test_no_header_401_when_verifier_only(tmp_path):
    assert make(tmp_path, "", verifier({})).get("/stats").status_code == 401


def test_unverified_email_403(tmp_path):
    c = make(tmp_path, "", verifier({"t": {"id": "u2", "email": "b@x.com"}}))
    assert c.get("/stats", headers=bearer("t")).status_code == 403


def test_auth_server_down_503(tmp_path):
    assert make(tmp_path, "", verifier({"t": "down"})).get("/stats", headers=bearer("t")).status_code == 503


def test_api_token_still_works_and_is_admin(tmp_path):
    c = make(tmp_path, "secret", verifier({}))
    assert c.get("/stats", headers={"X-API-Key": "secret"}).status_code == 200
    assert c.get("/auth/me", headers={"X-API-Key": "secret"}).json()["user"]["role"] == "admin"


def test_admin_email_gets_admin_role(tmp_path):
    c = make(tmp_path, "", verifier({"t": USER}, admins=["A@x.com"]))
    assert c.get("/auth/me", headers=bearer("t")).json()["user"]["role"] == "admin"


def test_health_public_and_me_reports_off(tmp_path):
    assert make(tmp_path, "s", verifier({})).get("/health").status_code == 200
    r = make(tmp_path, "", None).get("/auth/me").json()
    assert r == {"auth": False, "user": None}


def test_verify_result_is_cached():
    calls = []
    v = verifier({"t": USER}, calls=calls)
    v.verify("t")
    v.verify("t")
    assert len(calls) == 1
