"""AI Shayari Video Studio: bunyadi helpers (Task 85).

Ye module purane kisi feature ko nahi chhuta. Sab kuch SHAYARI_ENABLED flag
(default band) ke peeche hai aur kaam shayari_* files mein hota hai.
"""
import json
from pathlib import Path

from app.services import compliance

FLAG = "SHAYARI_ENABLED"
POEM_FILE = "shayari_poem.json"
LEDGER_FILE = "shayari_ledger.json"

SUPPORTED_LANGUAGES = ("Urdu", "Sindhi", "English", "Roman Urdu")
# Jin zabanon ki awaaz abhi tts.py se khud ban sakti hai (Sindhi Task 97 mein)
VOICE_READY = ("Urdu", "English")
SHORT_MAX_SECONDS = 90


class ShayariError(RuntimeError):
    pass


class ShayariDisabledError(ShayariError):
    pass


def enabled() -> bool:
    return compliance.env_value(FLAG, "false").strip().lower() in ("1", "true", "yes", "on")


def require_enabled() -> None:
    if not enabled():
        raise ShayariDisabledError("Shayari Studio band hai. .env mein SHAYARI_ENABLED=true likhein.")


def write_json(path, data) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
