"""Per-channel / per-video ESTIMATE: Gemini requests aur YouTube units. Asli paisa nahi (usage din ke hisaab se store hota hai)."""
from pathlib import Path

from app.core import db

SHORT_REQUESTS = 3
LONG_REQUESTS = 14
UPLOAD_UNITS = 1600


def _kind(v) -> str:
    rd = v.get("run_dir")
    return "long" if rd and (Path(rd) / "long_params.json").is_file() else "short"


def build(path, limit=200) -> dict:
    channels = {c["id"]: c["name"] for c in db.list_channels(path)}
    rows, per = [], {}
    for v in db.list_videos(path, None, None, limit):
        if v["status"] in ("queued", "generating"):
            continue
        kind = _kind(v)
        req = LONG_REQUESTS if kind == "long" else SHORT_REQUESTS
        units = UPLOAD_UNITS if v.get("youtube_id") else 0
        cid = v.get("channel_id")
        name = channels.get(cid, "(no channel)")
        g = per.setdefault(name, {"channel": name, "videos": 0, "short": 0, "long": 0, "published": 0,
                                  "failed": 0, "est_gemini_requests": 0, "est_youtube_units": 0})
        g["videos"] += 1
        g[kind] += 1
        g["published"] += 1 if v.get("youtube_id") else 0
        g["failed"] += 1 if v["status"] == "failed" else 0
        g["est_gemini_requests"] += req
        g["est_youtube_units"] += units
        rows.append({"id": v["id"], "title": v.get("title") or v.get("topic") or "", "channel": name,
                     "kind": kind, "status": v["status"], "est_gemini_requests": req, "est_youtube_units": units})
    return {"channels": sorted(per.values(), key=lambda x: x["est_gemini_requests"], reverse=True),
            "videos": rows[:50],
            "note": (f"Andaza: Short ~{SHORT_REQUESTS}, Long ~{LONG_REQUESTS} Gemini requests, upload {UPLOAD_UNITS} "
                     "YouTube units. Retry, redo aur chat ki requests shamil nahi. Veo ka kharcha track nahi hota. "
                     "Asli bill Google Cloud Billing mein dekhein.")}