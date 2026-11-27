"""Publish se pehle originality aur license ki jaanch (Task 80, hissa 1)."""
import json
import os
import re
import sqlite3
from pathlib import Path

from app.core.config import BASE_DIR, settings

AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
SHINGLE = 5
SIM_WARN = 0.35
SIM_BLOCK = 0.60
MIN_WORDS = 6
SKIP_KEYS = {"query", "search_query", "keywords", "mood", "clip", "path", "url", "visual", "visuals", "tags"}


def setting(name, default):
    """Settings se value, bade ya chhote harf ke naam se. Na mile to default."""
    for key in (name, name.lower()):
        value = getattr(settings, key, None)
        if value:
            return value
    return default


def guard_enabled() -> bool:
    return env_value("COMPLIANCE_GUARD", "true").strip().lower() not in ("0", "false", "no", "off")


def _get(row, key):
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return None


def _norm_title(title) -> str:
    return re.sub(r"[^a-z0-9\u0600-\u06ff\u0900-\u097f]+", " ", (title or "").lower()).strip()


def _title_of(seo_json):
    try:
        return json.loads(seo_json).get("title") if seo_json else None
    except (ValueError, AttributeError):
        return None


def _strings(obj, out) -> None:
    if isinstance(obj, str):
        if len(obj.split()) >= MIN_WORDS:
            out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() not in SKIP_KEYS:
                _strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _strings(v, out)


def script_text(run_dir) -> str:
    """Run folder ke script ka text (long_script.json ya storyboard.json). Na mile to khali."""
    if not run_dir:
        return ""
    root = Path(run_dir)
    for name in ("long_script.json", "storyboard.json"):
        f = root / name
        if not f.is_file():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out: list[str] = []
        _strings(data, out)
        if out:
            return " ".join(out)
    return ""


def _shingles(text: str) -> set:
    words = re.findall(r"\w+", text.lower())
    if len(words) < SHINGLE:
        return set()
    return {" ".join(words[i:i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}


def similarity(a: str, b: str) -> float:
    sa, sb = _shingles(a), _shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def unlicensed_tracks(music_dir=None) -> list[str]:
    root = Path(music_dir) if music_dir else Path(setting("MUSIC_DIR", Path(BASE_DIR) / "assets" / "music"))
    if not root.is_dir():
        return []
    tracks = [p for p in root.rglob("*") if p.suffix.lower() in AUDIO_EXT]
    if not tracks:
        return []
    lic = root / "LICENSES.md"
    if not lic.is_file():
        return sorted({p.name for p in tracks})
    text = lic.read_text(encoding="utf-8", errors="ignore").lower()
    return sorted({p.name for p in tracks if p.name.lower() not in text})


def _other_videos(db_path, video_id) -> list[dict]:
    con = sqlite3.connect(db_path)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT id, seo_json, run_dir FROM videos WHERE id != ? AND status NOT IN ('failed', 'rejected')",
            (-1 if video_id is None else video_id,)).fetchall()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []
    finally:
        con.close()


def check_compliance(db_path, video, music_dir=None) -> dict:
    """{'ok': bool, 'blocking': [...], 'warnings': [...]}. Kuch badalta nahi, kam data par crash nahi karta."""
    blocking: list[str] = []
    warnings: list[str] = []
    title = _norm_title(_title_of(_get(video, "seo_json")))
    mine = script_text(_get(video, "run_dir"))

    for other in _other_videos(db_path, _get(video, "id")):
        other_title = _norm_title(_title_of(other.get("seo_json")))
        if title and other_title and title == other_title:
            blocking.append(f"title video #{other['id']} jaisa hi hai")
        if mine:
            sim = similarity(mine, script_text(other.get("run_dir")))
            if sim >= SIM_BLOCK:
                blocking.append(f"script video #{other['id']} se {sim:.0%} milta hai")
            elif sim >= SIM_WARN:
                warnings.append(f"script video #{other['id']} se {sim:.0%} milta hai")

    bad = unlicensed_tracks(music_dir)
    if bad:
        blocking.append("music ka license record nahi: " + ", ".join(bad[:5]))

    run_dir = _get(video, "run_dir")
    if run_dir:
        root = Path(run_dir)
        if (root / "long_package.json").is_file() and not (root / "visual_credits.json").is_file():
            warnings.append("visual_credits.json nahi mili (clips ka record)")
    if run_dir:
        try:
            o = json.loads((Path(run_dir) / "originality.json").read_text(encoding="utf-8"))
            if o.get("verdict") == "weak":
                warnings.append(f"originality score kam hai ({o.get('score')}/10)")
        except (OSError, ValueError, AttributeError):
            pass
    if run_dir and (Path(run_dir) / "shayari_poem.json").is_file():
        try:
            from app.services import shayari_checklist
            extra = shayari_checklist.build_checklist(db_path, run_dir)
            blocking.extend(extra["blocking"])
            warnings.extend(extra["warnings"])
        except Exception as exc:  # noqa: BLE001
            warnings.append("Shayari checklist chal nahi saki: " + str(exc)[:100])
    return {"ok": not blocking, "blocking": blocking, "warnings": warnings}

def env_value(name, default=""):
    """os.environ se, warna project ki .env file se. Na mile to default."""
    v = os.environ.get(name)
    if v is not None and v != "":
        return v
    try:
        for line in (Path(BASE_DIR) / ".env").read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            if key.strip() == name:
                return val.strip().strip('"').strip("'")
    except OSError:
        pass
    return default


def synthetic_disclosure() -> bool:
    return env_value("SYNTHETIC_DISCLOSURE", "false").strip().lower() in ("1", "true", "yes", "on")


def min_gap_minutes() -> int:
    try:
        return max(0, int(float(env_value("PUBLISH_MIN_GAP_MINUTES", "0"))))
    except ValueError:
        return 0


def minutes_since_last_publish(db_path, now=None):
    """Pichli upload ko kitne minute hue. Koi upload nahi ya waqt samajh na aaye to None."""
    from datetime import datetime
    con = sqlite3.connect(db_path)
    try:
        row = con.execute("SELECT MAX(published_at) FROM videos WHERE published_at IS NOT NULL").fetchone()
    except sqlite3.Error:
        return None
    finally:
        con.close()
    if not row or not row[0]:
        return None
    try:
        last = datetime.fromisoformat(str(row[0]).replace("Z", "")[:19])
    except ValueError:
        return None
    return ((now or datetime.now()) - last).total_seconds() / 60
