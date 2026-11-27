"""Google login (Supabase PKCE): browser Google par jata hai, wapas ?code=...&s=... ke saath aata hai."""
import base64
import hashlib
import json
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

from app.api.auth import ROOT
from app.services.supabase_auth import AuthError

PENDING = ROOT / "data" / "oauth_pending.json"
TTL = 600
MAX_PENDING = 50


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


def make_pkce():
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def start_google(auth, redirect_base, path=PENDING, clock=time.time):
    """Google login ka URL. Verifier file mein state ke naam se rakhta hai."""
    now = clock()
    pending = {k: v for k, v in _load(path).items() if now - v.get("t", 0) < TTL}
    while len(pending) >= MAX_PENDING:
        pending.pop(next(iter(pending)))
    state = secrets.token_urlsafe(12)
    verifier, challenge = make_pkce()
    pending[state] = {"v": verifier, "t": now}
    _save(path, pending)
    params = {"provider": "google",
              "redirect_to": f"{redirect_base.rstrip('/')}/?{urlencode({'s': state})}",
              "code_challenge": challenge, "code_challenge_method": "s256"}
    return f"{auth.url}/auth/v1/authorize?{urlencode(params)}"


def finish_google(auth, code, state, path=PENDING, clock=time.time):
    """Wapas aaye code ko session mein badalta hai. State sirf ek dafa chalti hai."""
    pending = _load(path)
    entry = pending.pop(state, None)
    _save(path, pending)
    if not entry or clock() - entry.get("t", 0) > TTL:
        raise AuthError("Google login ka waqt khatam ya link purana hai, dobara koshish karein")
    data = auth._call("POST", "/token", {"auth_code": code, "code_verifier": entry["v"]},
                      params={"grant_type": "pkce"})
    session = auth._session(data)
    if session is None:
        raise AuthError("Google se login mukammal nahi hua")
    return session
