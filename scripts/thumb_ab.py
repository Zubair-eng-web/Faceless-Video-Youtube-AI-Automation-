"""Thumbnail A/B. Usage:
  python -m scripts.thumb_ab create <video_id> "TEXT B" "TEXT C" [--video path.mp4]
  python -m scripts.thumb_ab tick <video_id>      (roz ya har kuch ghante chalayen)
  python -m scripts.thumb_ab report <video_id>
  python -m scripts.thumb_ab apply <video_id>     (winner thumbnail permanent lagana)"""
import argparse
import sys
from pathlib import Path

from app.core import db
from app.core.config import settings
from app.services import thumb_ab, youtube as yt
from app.services.youtube_stats import fetch_stats


def _video(video_id):
    v = db.get_video(settings.db_path, video_id)
    if not v:
        sys.exit(f"Video {video_id} nahi mili")
    return v


def _service(v):
    if not v.get("youtube_id"):
        sys.exit("Ye video YouTube par upload nahi hui (youtube_id nahi)")
    return yt.build_service(yt.load_credentials(v["channel_id"]))


def _find_video_file(v, given):
    if given:
        return Path(given)
    run_dir = v.get("run_dir")
    if run_dir:
        found = sorted(p for p in Path(run_dir).rglob("*.mp4") if "chunk" not in p.name and "before_fix" not in p.name)
        if found:
            return max(found, key=lambda p: p.stat().st_size)
    sys.exit("Video file nahi mili, --video path.mp4 dein. Maujooda keys: " + ", ".join(sorted(v.keys())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["create", "tick", "report", "apply"])
    ap.add_argument("video_id", type=int)
    ap.add_argument("texts", nargs="*")
    ap.add_argument("--video")
    a = ap.parse_args()
    v = _video(a.video_id)
    dbp = settings.db_path

    if a.cmd == "create":
        if not a.texts:
            sys.exit('Kam az kam ek text dein: create 6 "TEXT B" "TEXT C"')
        base = v.get("thumbnail_path")
        if not base:
            sys.exit("Is video ka asli thumbnail nahi hai")
        vf = _find_video_file(v, a.video)
        out = thumb_ab.create_variants(dbp, a.video_id, base, vf, a.texts[:2], Path(base).parent)
        for x in out:
            print(f"{x['label']}: {x['path']}")
    elif a.cmd == "tick":
        svc = _service(v)
        views = fetch_stats(svc, [v["youtube_id"]]).get(v["youtube_id"], {}).get("views")
        if views is None:
            sys.exit("YouTube se views nahi mile")
        print(thumb_ab.rotate(dbp, a.video_id, v["youtube_id"], svc, views))
    elif a.cmd == "report":
        r = thumb_ab.report(dbp, a.video_id)
        for i in r["variants"]:
            print(f"{i['label']}: {i['views']} views, {i['hours']}h, {i['views_per_day']}/din")
        print("Winner:", r["winner"]["label"] if r["winner"] else "-", "|", r["note"])
    else:
        print("Lag gayi:", thumb_ab.apply_winner(dbp, a.video_id, v["youtube_id"], _service(v)))


if __name__ == "__main__":
    main()
