"""Urdu pronunciation dictionary: sirf awaaz (TTS) ke text par lagti hai, captions par nahi.
File: assets/pronunciation_ur.json  {"asli lafz": "awaaz ke liye spelling"}"""
import json
import re
from pathlib import Path

from app.core.config import BASE_DIR

DICT_FILE = Path(BASE_DIR) / "assets" / "pronunciation_ur.json"
TATWEEL = "\u0640"


def load_rules(path=None) -> dict:
    try:
        data = json.loads(Path(path or DICT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in data.items() if str(k).strip()} if isinstance(data, dict) else {}


def add_rule(word, spelling, path=None) -> dict:
    p = Path(path or DICT_FILE)
    rules = load_rules(p)
    rules[word.strip()] = spelling.strip()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
    return rules


def apply(text, language, rules=None) -> str:
    if language not in ("Urdu", "Sindhi"):
        return text
    out = str(text).replace(TATWEEL, "")
    rules = load_rules() if rules is None else rules
    for word in sorted(rules, key=len, reverse=True):
        out = re.sub(r"(?<!\w)" + re.escape(word) + r"(?!\w)", rules[word], out)
    return out