"""Web se YouTube connect: Google par bhej kar code wapas lena (PKCE + single-use state)."""
import json
import os
import secrets
import time
from pathlib import Path

from app.api.auth import ROOT, load_env
from app.services.token_crypto import save_token
from app.services.youtube import (DEFAULT_CLIENT_SECRET, SCOPES, YouTubeAuthError, token_path)

PENDING = ROOT / "data" / "yt_oauth_pending.json"
TTL = 600
MAX_PENDING = 50
DEFAULT_REDIRECT = "http://localhost:8001/youtube/oauth/callback"


def _load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def redirect_uri() -> str:
    uri = load_env("YOUTUBE_REDIRECT_URI") or DEFAULT_REDIRECT
    if uri.startswith(("http://localhost", "http://127.0.0.1")):
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")  # sirf local testing
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
    return uri


def default_factory(secret, scopes, redirect, code_verifier):
    from google_auth_oauthlib.flow import Flow
    return Flow.from_client_secrets_file(secret, scopes=scopes, redirect_uri=redirect,
                                         code_verifier=code_verifier)


def start(channel_id, user_id=None, path=PENDING, secret=None, redirect=None,
          factory=default_factory, clock=time.time) -> str:
    """Google login ka URL. Channel aur verifier state ke naam se file mein rakhta hai."""
    secret = Path(secret or DEFAULT_CLIENT_SECRET)
    if not secret.exists():
        raise YouTubeAuthError(f"client_secret.json nahi mili: {secret}")
    redirect = redirect or redirect_uri()
    now = clock()
    pending = {k: v for k, v in _load(path).items() if now - v.get("t", 0) < TTL}
    while len(pending) >= MAX_PENDING:
        pending.pop(next(iter(pending)))
    state = secrets.token_urlsafe(16)
    flow = factory(str(secret), SCOPES, redirect, None)
    url, _ = flow.authorization_url(access_type="offline", prompt="consent", state=state)
    pending[state] = {"channel_id": int(channel_id), "user_id": user_id,
                      "v": getattr(flow, "code_verifier", None), "t": now}
    _save(path, pending)
    return url


def finish(code, state, path=PENDING, tokens_dir=None, secret=None, redirect=None,
           factory=default_factory, clock=time.time, key=None) -> int:
    """Code ko token mein badal kar channel ke naam par (encrypted) save karta hai. Channel id wapas."""
    pending = _load(path)
    entry = pending.pop(state, None)
    _save(path, pending)
    if not entry or clock() - entry.get("t", 0) > TTL:
        raise YouTubeAuthError("Connect ka link purana ya galat hai, dobara koshish karein")
    secret = Path(secret or DEFAULT_CLIENT_SECRET)
    if not secret.exists():
        raise YouTubeAuthError(f"client_secret.json nahi mili: {secret}")
    flow = factory(str(secret), SCOPES, redirect or redirect_uri(), entry.get("v"))
    flow.fetch_token(code=code)
    creds = flow.credentials
    if not getattr(creds, "refresh_token", None):
        raise YouTubeAuthError("Google ne refresh token nahi diya. App access hata kar dobara connect karein")
    save_token(token_path(entry["channel_id"], tokens_dir), creds.to_json(), key=key)
    return entry["channel_id"]
