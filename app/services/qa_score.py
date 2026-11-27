"""Video QA score: maujooda quality reports (quality.json / long_quality.json) ke upar 0-100 score,
category breakdown, extra sasti checks aur review notes. quality.py nahi badla."""
import json
import re
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path

CATEGORIES = ("video", "audio", "captions", "scenes", "duration")
CODE_CAT = {
    "missing_file": "video", "probe_failed": "video", "analysis_failed": "video", "resolution": "video",
    "black_frames": "video", "aspect_ratio": "video",
    "no_audio": "audio", "silent_audio": "audio", "quiet_audio": "audio", "long_silence": "audio",
    "audio_clipping": "audio",
    "no_captions": "captions", "caption_count": "captions", "caption_order": "captions", "caption_late": "captions",
    "missing_clip": "scenes", "clip_file": "scenes", "clip_short": "scenes", "duplicate_scenes": "scenes",
    "duration": "duration",
}
PENALTY = {"error": 15, "warning": 4}
MAX_VOL_RE = re.compile(r"max_volume:\s*(-?[\d.]+)\s*dB")


def category(code: str) -> str:
    if code in CODE_CAT:
        return CODE_CAT[code]
    for key, cat in (("caption", "captions"), ("audio", "audio"), ("scene", "scenes"), ("clip", "scenes"),
                     ("duration", "duration")):
        if key in code:
            return cat
    return "video"


def load_report(run_dir, quality_json=None):
    """(source_name, report dict) ya (None, None)."""
    if run_dir:
        for name in ("long_quality.json", "quality.json"):
            f = Path(run_dir) / name
            try:
                if f.exists():
                    data = json.loads(f.read_text(encoding="utf-8-sig"))
                    if isinstance(data, dict) and isinstance(data.get("issues"), list):
                        return name, data
            except (OSError, ValueError):
                continue
    if quality_json:
        try:
            data = json.loads(quality_json) if isinstance(quality_json, str) else quality_json
            if isinstance(data, dict) and isinstance(data.get("issues"), list):
                return "database", data
        except ValueError:
            pass
    return None, None


def _issue(level, code, message, extra=True):
    return {"level": level, "code": code, "message": message, "category": category(code), "extra": extra}


def extra_issues(run_dir, stats, deep=False) -> list:
    out = []
    w, h = stats.get("width"), stats.get("height")
    if w and h:
        ratio = float(w) / float(h)
        if abs(ratio - 9 / 16) > 0.02 and abs(ratio - 16 / 9) > 0.02:
            out.append(_issue("warning", "aspect_ratio", f"Aspect ratio {w}x{h} na 9:16 hai na 16:9"))
    if run_dir:
        f = Path(run_dir) / "clips.json"
        try:
            clips = json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else []
        except (OSError, ValueError):
            clips = []
        seen = {}
        for c in clips if isinstance(clips, list) else []:
            if isinstance(c, dict) and c.get("clip_id") is not None:
                seen.setdefault(c["clip_id"], []).append(c.get("scene_number"))
        for cid, scenes in seen.items():
            if len(scenes) > 1:
                out.append(_issue("warning", "duplicate_scenes",
                                  f"Same clip ({cid}) scenes {scenes} mein dobara use hui"))
        if deep:
            video = Path(run_dir) / "video.mp4"
            if video.exists():
                try:
                    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(video),
                                        "-af", "volumedetect", "-vn", "-f", "null", "-"],
                                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                                       timeout=300)
                    m = MAX_VOL_RE.search(r.stderr or "")
                    if m and float(m.group(1)) >= -0.1:
                        out.append(_issue("warning", "audio_clipping",
                                          f"Audio clipping ka khatra (max {m.group(1)} dB)"))
                except Exception:  # noqa: BLE001
                    pass
    return out


def _score(issues) -> int:
    return max(0, 100 - sum(PENALTY.get(i["level"], 4) for i in issues))


def grade(score: int) -> str:
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F"


def build_qa(run_dir, quality_json=None, deep=False, reviews=None) -> dict:
    source, report = load_report(run_dir, quality_json)
    if report is None:
        return {"available": False, "reason": "Quality report nahi mili (video abhi bani nahi ya check chala nahi)"}
    issues = []
    for i in report.get("issues", []):
        if isinstance(i, dict):
            code = str(i.get("code", "unknown"))
            issues.append(_issue(str(i.get("level", "warning")), code, str(i.get("message", "")), extra=False))
    stats = report.get("stats") if isinstance(report.get("stats"), dict) else {}
    issues += extra_issues(run_dir, stats, deep)
    reviews = reviews or {}
    for i in issues:
        rv = reviews.get(i["code"])
        i["review"] = rv
    score = _score(issues)
    cats = {c: _score([i for i in issues if i["category"] == c]) for c in CATEGORIES}
    errors = [i for i in issues if i["level"] == "error"]
    return {"available": True, "source": source, "score": score, "grade": grade(score),
            "passed": not errors, "categories": cats, "issues": issues, "stats": stats,
            "errors": len(errors), "warnings": len(issues) - len(errors),
            "unreviewed_errors": len([i for i in errors if not i.get("review")]), "deep": deep}


# ---------- reviews ----------
def _connect(path):
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    return con


def init_reviews(path) -> None:
    con = _connect(path)
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS qa_reviews (
            video_id INTEGER NOT NULL, code TEXT NOT NULL, status TEXT NOT NULL, note TEXT, ts TEXT,
            PRIMARY KEY (video_id, code))""")
        con.commit()
    finally:
        con.close()


def set_review(path, video_id, code, status, note="") -> dict:
    if status not in ("accepted", "needs_fix"):
        raise ValueError("status 'accepted' ya 'needs_fix' hona chahiye")
    con = _connect(path)
    try:
        con.execute("INSERT INTO qa_reviews (video_id, code, status, note, ts) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(video_id, code) DO UPDATE SET status=excluded.status, note=excluded.note, ts=excluded.ts",
                    (video_id, code, status, (note or "")[:500], datetime.now().isoformat(timespec="seconds")))
        con.commit()
    finally:
        con.close()
    return {"video_id": video_id, "code": code, "status": status, "note": note}


def get_reviews(path, video_id) -> dict:
    con = _connect(path)
    try:
        rows = con.execute("SELECT code, status, note, ts FROM qa_reviews WHERE video_id=?", (video_id,)).fetchall()
        return {r["code"]: {"status": r["status"], "note": r["note"], "ts": r["ts"]} for r in rows}
    finally:
        con.close()