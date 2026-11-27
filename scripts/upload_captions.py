"""Captions YouTube par upload. Usage:
  python -m scripts.upload_captions <video_id> [--language Urdu] [--name "Urdu"] [--dry-run]
Pehli baar: python -m scripts.connect_youtube <channel id> (naya force-ssl scope). 1 upload ~ 400 quota units."""
import argparse
import sys

from app.core import db
from app.core.config import settings
from app.services import captions_source, captions_srt, youtube as yt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_id", type=int)
    ap.add_argument("--language")
    ap.add_argument("--name")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    v = db.get_video(settings.db_path, a.video_id)
    if not v:
        sys.exit(f"Video {a.video_id} nahi mili")
    if not v.get("run_dir"):
        sys.exit("Is video ka run folder nahi hai")
    lang = a.language or v.get("language") or "English"
    srt = captions_source.build_run_srt(v["run_dir"])
    n = srt.read_text(encoding="utf-8").count("-->")
    print(f"SRT bani: {srt} ({n} cues), zabaan: {lang} -> {captions_srt.lang_code(lang)}")
    if a.dry_run:
        print("Dry run: upload nahi kiya")
        return
    if not v.get("youtube_id"):
        sys.exit("Video YouTube par upload nahi hui (youtube_id nahi)")
    if not captions_srt.has_caption_scope(v["channel_id"]):
        sys.exit(f"Channel {v['channel_id']} ke token mein force-ssl scope nahi. "
                 f"Chalayen: python -m scripts.connect_youtube {v['channel_id']}")
    svc = yt.build_service(yt.load_credentials(v["channel_id"]))
    cid = captions_srt.upload_caption(svc, v["youtube_id"], srt, lang, a.name or lang)
    print(f"Upload ho gayi, caption id: {cid} (~{captions_srt.CAPTION_QUOTA_UNITS} quota units)")


if __name__ == "__main__":
    main()
