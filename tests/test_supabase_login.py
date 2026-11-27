import pytest

from app.services.supabase_auth import AuthError, SupabaseAuth

SESSION = {"access_token": "a", "refresh_token": "r", "expires_in": 3600, "user": {"id": "u", "email": "x@y.com"}}


class Fake:
    def __init__(self, responses):
        self.responses, self.calls = responses, []

    def __call__(self, method, url, headers, json, params):
        self.calls.append((method, url, headers, json, params))
        r = self.responses[(method, url.split("/auth/v1")[1])]
        return r if isinstance(r, tuple) else (200, r)


def make(responses):
    f = Fake(responses)
    return SupabaseAuth("https://p.supabase.co", "anon", http=f, clock=lambda: 1000), f


def test_sign_in_returns_session_without_bearer_header():
    a, f = make({("POST", "/token"): SESSION})
    s = a.sign_in(" X@Y.com ", "pw")
    assert s == {"access_token": "a", "refresh_token": "r", "expires_at": 4600, "email": "x@y.com", "user_id": "u"}
    assert f.calls[0][4] == {"grant_type": "password"} and "Authorization" not in f.calls[0][2]
    assert f.calls[0][3]["email"] == "x@y.com"


def test_wrong_password_friendly_message():
    a, _ = make({("POST", "/token"): (400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"})})
    with pytest.raises(AuthError, match="galat"):
        a.sign_in("x@y.com", "bad")


def test_sign_up_needs_verification():
    a, _ = make({("POST", "/signup"): {"id": "u"}})
    r = a.sign_up("x@y.com", "longenough1")
    assert r["needs_verification"] is True and r["session"] is None


def test_sign_up_with_autoconfirm_gives_session():
    a, _ = make({("POST", "/signup"): SESSION})
    assert a.sign_up("x@y.com", "longenough1")["session"]["access_token"] == "a"


def test_signup_validation_before_network():
    a, f = make({})
    with pytest.raises(AuthError):
        a.sign_up("x@y.com", "short")
    with pytest.raises(AuthError):
        a.sign_up("nope", "longenough1")
    assert f.calls == []


def test_refresh():
    a, f = make({("POST", "/token"): SESSION})
    assert a.refresh("old")["refresh_token"] == "r"
    assert f.calls[0][4] == {"grant_type": "refresh_token"} and f.calls[0][3] == {"refresh_token": "old"}


def test_reset_flow():
    a, f = make({("POST", "/recover"): {}, ("POST", "/verify"): SESSION, ("PUT", "/user"): {}})
    a.send_reset_code("x@y.com")
    s = a.verify_reset_code("x@y.com", " 123456 ")
    a.update_password(s["access_token"], "newpassword1")
    assert f.calls[1][3] == {"type": "recovery", "email": "x@y.com", "token": "123456"}
    assert f.calls[2][0] == "PUT" and f.calls[2][2]["Authorization"] == "Bearer a"


def test_empty_reset_code_rejected():
    a, _ = make({})
    with pytest.raises(AuthError):
        a.verify_reset_code("x@y.com", "  ")


def test_needs_refresh():
    a, _ = make({})
    assert a.needs_refresh({"expires_at": 1030}) is True
    assert a.needs_refresh({"expires_at": 5000}) is False


def test_sign_out_ignores_errors():
    a, _ = make({("POST", "/logout"): (500, {})})
    a.sign_out("a")


def test_unknown_error_message_fallback():
    a, _ = make({("POST", "/recover"): (500, {})})
    with pytest.raises(AuthError, match="HTTP 500"):
        a.send_reset_code("x@y.com")


def test_auth_required_needs_flag_and_supabase(monkeypatch):
    from dashboard import auth_ui
    monkeypatch.setenv("SUPABASE_URL", "https://p.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "k")
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    assert auth_ui.auth_required() is True
    monkeypatch.setenv("AUTH_REQUIRED", "false")
    assert auth_ui.auth_required() is False
