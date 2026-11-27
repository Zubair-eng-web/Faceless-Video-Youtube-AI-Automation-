"""App settings: .env ki 5 safe settings parhna aur badalna (baqi keys ko haath nahi lagta)."""
import re
from pathlib import Path

from app.core.config import BASE_DIR

BOOLS = ("AUTO_PUBLISH", "AUTO_PRODUCE", "LONG_AUTO_APPROVE")
PRIVACY = ("private", "unlisted", "public")
DEFAULTS = {"AUTO_PUBLISH": "false", "AUTO_PRODUCE": "false", "LONG_AUTO_APPROVE": "false",
            "DEFAULT_PRIVACY": "private", "DAILY_UPLOAD_LIMIT": "5"}
RESTART_NEEDED = ("AUTO_PUBLISH", "AUTO_PRODUCE", "DEFAULT_PRIVACY", "DAILY_UPLOAD_LIMIT")


class SettingsError(ValueError):
    pass


def default_env_path() -> Path:
    return BASE_DIR / ".env"


def normalize(key: str, value) -> str:
    if key not in DEFAULTS:
        raise SettingsError(f"'{key}' badalne ki ijazat nahi hai")
    if key in BOOLS:
        v = str(value).strip().lower()
        if v in ("true", "1", "yes", "on"):
            return "true"
        if v in ("false", "0", "no", "off"):
            return "false"
        raise SettingsError(f"{key}: true ya false chahiye")
    if key == "DEFAULT_PRIVACY":
        v = str(value).strip().lower()
        if v not in PRIVACY:
            raise SettingsError(f"DEFAULT_PRIVACY in mein se ho: {', '.join(PRIVACY)}")
        return v
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise SettingsError("DAILY_UPLOAD_LIMIT number hona chahiye")
    if not 1 <= n <= 50:
        raise SettingsError("DAILY_UPLOAD_LIMIT 1 se 50 ke beech ho")
    return str(n)


def read_env_file(path) -> dict:
    p = Path(path)
    out = {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
            if m:
                out[m.group(1)] = m.group(2).strip('"').strip("'")
    return out


def get_app_settings(env_path=None) -> dict:
    raw = read_env_file(env_path or default_env_path())
    out = {}
    for k, d in DEFAULTS.items():
        try:
            v = normalize(k, raw.get(k, d))
        except SettingsError:
            v = d
        out[k] = (v == "true") if k in BOOLS else (int(v) if k == "DAILY_UPLOAD_LIMIT" else v)
    return out


def write_env_values(path, values: dict) -> None:
    p = Path(path)
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    pending = dict(values)
    out = []
    for line in lines:
        m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if m and m.group(1) in pending:
            out.append(f"{m.group(1)}={pending.pop(m.group(1))}")
        else:
            out.append(line)
    out += [f"{k}={v}" for k, v in pending.items()]
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    tmp.replace(p)


def update_app_settings(updates: dict, env_path=None) -> dict:
    clean = {k: normalize(k, v) for k, v in updates.items()}
    if not clean:
        raise SettingsError("Koi setting nahi bheji")
    # public_guard: public privacy ke sath bina review auto-approve nahi chalega
    if "DEFAULT_PRIVACY" in clean or "LONG_AUTO_APPROVE" in clean:
        current = get_app_settings(env_path)
        privacy = clean.get("DEFAULT_PRIVACY", current["DEFAULT_PRIVACY"])
        auto = clean.get("LONG_AUTO_APPROVE", "true" if current["LONG_AUTO_APPROVE"] else "false") == "true"
        if privacy == "public" and auto:
            raise SettingsError("public ke sath LONG_AUTO_APPROVE band hona chahiye (pehle LONG_AUTO_APPROVE=false karein)")
    write_env_values(env_path or default_env_path(), clean)
    return get_app_settings(env_path)
