"""Comment reply drafts. Usage:
  python -m scripts.comment_drafts fetch <video_id>        (comments + AI drafts, post nahi hota)
  python -m scripts.comment_drafts list [video_id] [--status pending]
  python -m scripts.comment_drafts approve <draft_id> [--text "apna jawab"]
  python -m scripts.comment_drafts reject <draft_id>
  python -m scripts.comment_drafts post <draft_id>         (sirf approved; 50 quota units)
Pehli baar: python -m scripts.connect_youtube <channel id> (force-ssl scope)."""
import argparse
import sys

from app.agents.seo_agent import SEOPack
from app.core import db
from app.core.config import settings
from app.services import comment_drafts as cd, youtube as yt
from app.services.captions_srt import has_caption_scope
from app.services.gemini_client import make_gemini_client


def _video(video_id):
    v = db.get_video(settings.db_path, video_id)
    if not v:
        sys.exit(f"Video {video_id} nahi mili")
    if not v.get("youtube_id"):
        sys.exit("Video YouTube par upload nahi hui (youtube_id nahi)")
    if not has_caption_scope(v["channel_id"]):
        sys.exit(f"force-ssl scope nahi. Chalayen: python -m scripts.connect_youtube {v['channel_id']}")
    return v


def _service(v):
    return yt.build_service(yt.load_credentials(v["channel_id"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "list", "approve", "reject", "post"])
    ap.add_argument("id", type=int, nargs="?")
    ap.add_argument("--text")
    ap.add_argument("--status")
    a = ap.parse_args()
    dbp = settings.db_path
    try:
        if a.cmd == "fetch":
            if a.id is None:
                sys.exit("video id dein")
            v = _video(a.id)
            try:
                title = SEOPack.model_validate_json(v["seo_json"]).title
            except Exception:  # noqa: BLE001
                title = ""
            comments = cd.fetch_comments(_service(v), v["youtube_id"])
            print(f"{len(comments)} naye comments (bina reply)")
            print(cd.draft_comments(dbp, a.id, comments, make_gemini_client(), title=title))
        elif a.cmd == "list":
            for d in cd.list_drafts(dbp, a.id, a.status):
                print(f"#{d['id']} [{d['status']}] video {d['video_id']} | {d['author']}: {d['comment_text'][:80]}")
                print(f"     -> {d['draft'][:120]}")
        elif a.cmd == "approve":
            print("Approved:", cd.approve(dbp, a.id, a.text)["draft"])
        elif a.cmd == "reject":
            print("Rejected:", cd.reject(dbp, a.id)["status"])
        else:
            d = cd.list_drafts(dbp)
            row = next((x for x in d if x["id"] == a.id), None)
            if not row:
                sys.exit("Draft nahi mila")
            res = cd.post_approved(dbp, a.id, _service(_video(row["video_id"])))
            print(f"Post ho gaya (reply id {res['reply_id']}, ~{cd.POST_QUOTA_UNITS} quota units)")
    except cd.CommentError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
