"""Supabase Auth REST: signup, login, refresh, reset password, logout. Sirf anon key chalti hai."""
import time

import httpx

from app.api.auth import load_env

MIN_PASSWORD = 8
FRIENDLY = {
    "invalid_credentials": "Email ya password galat hai",
    "email_not_confirmed": "Pehle email verify karein (inbox ya spam mein link dekhein)",
    "weak_password": "Password kamzor hai, kam az kam 8 harf rakhein",
    "over_email_send_rate_limit": "Email bohat jaldi jaldi bheji gayi, thori der baad try karein",
    "over_request_rate_limit": "Bohat zyada koshishein, thori der baad try karein",
    "otp_expired": "Code galat ya purana hai, naya code mangwayein",
    "same_password": "Naya password purane se alag rakhein",
}


class AuthError(RuntimeError):
    pass


def _default_http(method, url, headers, json, params):
    try:
        r = httpx.request(method, url, headers=headers, json=json, params=params, timeout=15)
    except httpx.HTTPError as exc:
        raise AuthError("Auth server tak pohanch nahi saka, internet check karein") from exc
    try:
        data = r.json() if r.content else {}
    except ValueError:
        data = {}
    return r.status_code, data if isinstance(data, dict) else {}


def _message(status, data):
    code = data.get("error_code")
    if isinstance(code, str) and code in FRIENDLY:
        return FRIENDLY[code]
    text = data.get("msg") or data.get("message") or data.get("error_description") or data.get("error")
    return str(text) if text else f"Auth error (HTTP {status})"


def check_email(email) -> str:
    email = (email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise AuthError("Email sahi likhein")
    return email


def check_password(password) -> str:
    if len(password or "") < MIN_PASSWORD:
        raise AuthError(f"Password kam az kam {MIN_PASSWORD} harf ka ho")
    return password


class SupabaseAuth:
    def __init__(self, url, anon_key, http=None, clock=time.time):
        self.url = url.rstrip("/")
        self.anon_key = anon_key
        self._http = http or _default_http
        self._clock = clock

    @classmethod
    def from_env(cls):
        url, key = load_env("SUPABASE_URL"), load_env("SUPABASE_ANON_KEY")
        return cls(url, key) if url and key else None

    def _call(self, method, path, body=None, token=None, params=None):
        headers = {"apikey": self.anon_key, "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        status, data = self._http(method, f"{self.url}/auth/v1{path}", headers, body, params)
        if status >= 400:
            raise AuthError(_message(status, data))
        return data

    def _session(self, data):
        if not data.get("access_token"):
            return None
        user = data.get("user") or {}
        return {"access_token": data["access_token"], "refresh_token": data.get("refresh_token", ""),
                "expires_at": self._clock() + int(data.get("expires_in") or 3600),
                "email": user.get("email", ""), "user_id": user.get("id", "")}

    def sign_up(self, email, password) -> dict:
        data = self._call("POST", "/signup", {"email": check_email(email), "password": check_password(password)})
        session = self._session(data)
        return {"session": session, "needs_verification": session is None}

    def sign_in(self, email, password) -> dict:
        if not password:
            raise AuthError("Password likhein")
        data = self._call("POST", "/token", {"email": check_email(email), "password": password},
                          params={"grant_type": "password"})
        session = self._session(data)
        if session is None:
            raise AuthError("Login nahi ho saka")
        return session

    def refresh(self, refresh_token) -> dict:
        data = self._call("POST", "/token", {"refresh_token": refresh_token}, params={"grant_type": "refresh_token"})
        session = self._session(data)
        if session is None:
            raise AuthError("Session khatam, dobara login karein")
        return session

    def send_reset_code(self, email) -> None:
        self._call("POST", "/recover", {"email": check_email(email)})

    def verify_reset_code(self, email, code) -> dict:
        code = (code or "").strip()
        if not code:
            raise AuthError("Email wala code likhein")
        data = self._call("POST", "/verify", {"type": "recovery", "email": check_email(email), "token": code})
        session = self._session(data)
        if session is None:
            raise AuthError("Code qabool nahi hua")
        return session

    def update_password(self, access_token, new_password) -> None:
        self._call("PUT", "/user", {"password": check_password(new_password)}, token=access_token)

    def sign_out(self, access_token) -> None:
        try:
            self._call("POST", "/logout", token=access_token)
        except AuthError:
            pass  # local session to hat hi jayegi

    def needs_refresh(self, session, margin: int = 60) -> bool:
        return self._clock() >= session.get("expires_at", 0) - margin
