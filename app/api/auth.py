"""API login: API_TOKEN (admin/service) ya Supabase JWT (user). Dono khali ho to login band."""
import hmac
import os
import time
from pathlib import Path

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_PATHS = {"/health", "/youtube/oauth/callback"}
FILE_SUFFIXES = ("/file", "/thumbnail", "/download")  # browser header nahi bhej sakta, in par ?token= chalta hai
SERVICE_USER = {"id": "service", "email": "", "role": "admin"}


class AuthUnavailable(RuntimeError):
    pass


class EmailNotVerified(RuntimeError):
    pass


def load_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    try:
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip("'\"")
    except OSError:
        pass
    return ""


def load_token() -> str:
    """API_TOKEN environment se, warna project ki .env file se."""
    return load_env("API_TOKEN")


def _same(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())


def _default_http(url, headers):
    try:
        r = httpx.get(url, headers=headers, timeout=10)
    except httpx.HTTPError as exc:
        raise AuthUnavailable("Auth server tak pohanch nahi saka") from exc
    try:
        data = r.json() if r.status_code == 200 else {}
    except ValueError:
        data = {}
    return r.status_code, data


class SupabaseVerifier:
    """Supabase access token ko /auth/v1/user se verify karta hai (60s cache)."""

    def __init__(self, url, anon_key, admin_emails=(), http=None, ttl=60, clock=time.monotonic):
        self.url = url.rstrip("/")
        self.anon_key = anon_key
        self.admin_emails = {e.strip().lower() for e in admin_emails if e.strip()}
        self._http = http or _default_http
        self._ttl = ttl
        self._clock = clock
        self._cache: dict = {}

    @classmethod
    def from_env(cls):
        url, key = load_env("SUPABASE_URL"), load_env("SUPABASE_ANON_KEY")
        if not (url and key):
            return None
        return cls(url, key, admin_emails=load_env("ADMIN_EMAILS").split(","))

    def verify(self, jwt: str):
        """User dict, ya None (token galat). EmailNotVerified / AuthUnavailable uthata hai."""
        now = self._clock()
        hit = self._cache.get(jwt)
        if hit and hit[0] > now:
            return hit[1]
        status, data = self._http(f"{self.url}/auth/v1/user",
                                  {"apikey": self.anon_key, "Authorization": f"Bearer {jwt}"})
        if status in (401, 403):
            return None
        if status != 200 or not data.get("id"):
            raise AuthUnavailable(f"Auth server ne HTTP {status} diya")
        if not (data.get("email_confirmed_at") or data.get("confirmed_at")):
            raise EmailNotVerified("Pehle apni email verify karein")
        email = (data.get("email") or "").lower()
        role = "admin" if email in self.admin_emails else "user"
        user = {"id": data["id"], "email": email, "role": role}
        if len(self._cache) > 500:
            self._cache.clear()
        self._cache[jwt] = (now + self._ttl, user)
        return user


def _bearer(request) -> str:
    auth = request.headers.get("authorization", "")
    return auth[7:].strip() if auth.lower().startswith("bearer ") else ""


async def identify(request, token: str, verifier):
    """Service user, Supabase user, ya None."""
    if token:
        if _same(request.headers.get("x-api-key", ""), token) or _same(_bearer(request), token):
            return SERVICE_USER
        if request.method == "GET" and request.url.path.endswith(FILE_SUFFIXES) \
                and _same(request.query_params.get("token", ""), token):
            return SERVICE_USER
    jwt = _bearer(request)
    if not jwt and request.method == "GET" and request.url.path.endswith(FILE_SUFFIXES):
        jwt = request.query_params.get("token", "")  # video/thumbnail/download links
    if verifier and jwt:
        return await run_in_threadpool(verifier.verify, jwt)
    return None


def install_auth(app, token=None, verifier=None) -> bool:
    """Token ya verifier ho to har route (sirf /health chhor kar) par login. True = login on."""
    under_test = bool(os.environ.get("PYTEST_CURRENT_TEST"))  # tests ko .env ka token/Supabase na lagay
    if token is None:
        token = "" if under_test else load_token()
    if verifier is None and not under_test:
        verifier = SupabaseVerifier.from_env()
    token = (token or "").strip()
    app.state.auth_enabled = bool(token) or verifier is not None

    @app.get("/auth/me")
    def me(request: Request):
        return {"auth": app.state.auth_enabled, "user": getattr(request.state, "user", None)}

    if not app.state.auth_enabled:
        return False

    @app.middleware("http")
    async def _auth(request, call_next):
        if request.method == "OPTIONS" or request.url.path in PUBLIC_PATHS:
            return await call_next(request)
        try:
            user = await identify(request, token, verifier)
        except EmailNotVerified as exc:
            return JSONResponse({"detail": str(exc)}, status_code=403)
        except AuthUnavailable as exc:
            return JSONResponse({"detail": str(exc)}, status_code=503)
        if user is None:
            return JSONResponse({"detail": "Login zaroori hai: API token ya login token galat/missing"},
                                status_code=401)
        request.state.user = user
        return await call_next(request)

    return True
