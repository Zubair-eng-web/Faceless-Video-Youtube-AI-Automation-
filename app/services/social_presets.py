"""Task 112: social presets, metadata jaanch aur publishing checklist.

Sirf logic hai: koi network ya YouTube call nahi. Auto publish aap ki
ijazat (owner_approved) ke baghair kabhi ready nahi hota.
"""
from __future__ import annotations

import re
from typing import Any

PRESETS: dict[str, dict[str, Any]] = {
    "youtube_long": {
        "label": "YouTube Long 16:9", "ratio": "16:9",
        "width": 1920, "height": 1080, "max_seconds": None,
        "title_max": 100, "description_max": 5000,
        "tags_max_chars": 500, "hashtags_max": 15,
    },
    "youtube_short": {
        "label": "YouTube Short 9:16", "ratio": "9:16",
        "width": 1080, "height": 1920, "max_seconds": 90,
        "title_max": 100, "description_max": 5000,
        "tags_max_chars": 500, "hashtags_max": 15,
    },
    "square_1x1": {
        "label": "Square 1:1", "ratio": "1:1",
        "width": 1080, "height": 1080, "max_seconds": 90,
        "title_max": 100, "description_max": 5000,
        "tags_max_chars": 500, "hashtags_max": 15,
    },
}


def list_presets() -> list[dict]:
    return [dict(key=k, **v) for k, v in PRESETS.items()]


def get_preset(key: str) -> dict:
    if key not in PRESETS:
        raise ValueError("Unknown preset: %s" % key)
    return PRESETS[key]


def preset_for_size(width: int, height: int):
    for k, v in PRESETS.items():
        if v["width"] == width and v["height"] == height:
            return k
    return None


def _issue(level: str, field: str, message: str) -> dict:
    return {"level": level, "field": field, "message": message}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def tags_length(tags: list[str]) -> int:
    total = sum(len(t) + (2 if " " in t else 0) for t in tags)
    if tags:
        total += len(tags) - 1
    return total


def validate_metadata(preset_key: str, meta: dict) -> list[dict]:
    p = get_preset(preset_key)
    issues: list[dict] = []
    title = str(meta.get("title") or "").strip()
    desc = str(meta.get("description") or "")
    tags = [str(t).strip() for t in (meta.get("tags") or []) if str(t).strip()]

    if not title:
        issues.append(_issue("error", "title", "Title khali hai"))
    elif len(title) > p["title_max"]:
        issues.append(_issue("error", "title", "Title %d se lamba hai" % p["title_max"]))
    if len(desc) > p["description_max"]:
        issues.append(_issue("error", "description", "Description %d se lambi hai" % p["description_max"]))
    for field, text in (("title", title), ("description", desc)):
        if "<" in text or ">" in text:
            issues.append(_issue("error", field, "< ya > YouTube mein allowed nahi"))
    if tags_length(tags) > p["tags_max_chars"]:
        issues.append(_issue("error", "tags", "Tags %d characters se zyada hain" % p["tags_max_chars"]))
    hashtags = re.findall(r"#\w+", desc)
    if len(hashtags) > p["hashtags_max"]:
        issues.append(_issue("error", "hashtags", "%d se zyada hashtags: YouTube sab ignore kar deta hai" % p["hashtags_max"]))

    w, h = _num(meta.get("width")), _num(meta.get("height"))
    if w and h and (int(w), int(h)) != (p["width"], p["height"]):
        issues.append(_issue("error", "size", "Size %dx%d chahiye" % (p["width"], p["height"])))
    dur = _num(meta.get("duration_seconds"))
    if dur and p["max_seconds"] and dur > p["max_seconds"]:
        issues.append(_issue("error", "duration", "Dauraniya %d second se zyada hai" % p["max_seconds"]))
    return issues


def publishing_checklist(preset_key: str, meta: dict) -> dict:
    issues = validate_metadata(preset_key, meta)
    bad = {i["field"] for i in issues if i["level"] == "error"}

    def item(key, label, ok, auto):
        return {"key": key, "label": label, "ok": bool(ok), "auto": auto}

    items = [
        item("title", "Title theek hai", "title" not in bad, True),
        item("description", "Description aur hashtags theek hain",
             not ({"description", "hashtags"} & bad), True),
        item("tags", "Tags hadd ke andar", "tags" not in bad, True),
        item("size", "Video size preset se match", "size" not in bad, True),
        item("duration", "Dauraniya hadd ke andar", "duration" not in bad, True),
        item("thumbnail", "Thumbnail maujood", meta.get("thumbnail"), True),
        item("credits", "Clips/music ka license aur credits", meta.get("credits_ok"), False),
        item("disclosure", "AI/synthetic content disclosure", meta.get("synthetic_disclosure"), False),
        item("facts", "Facts khud dekh liye", meta.get("facts_reviewed"), False),
        item("owner_approved", "Aap ne publish ki ijazat di", meta.get("owner_approved") is True, False),
    ]
    return {"items": items, "issues": issues, "ready": all(i["ok"] for i in items)}