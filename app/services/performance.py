"""Content Performance Intelligence: published videos ke stats ka hisaab (koi network ya Gemini nahi).
Retention aur asli CTR yahan nahi, wo YouTube Analytics API ke scope se aate hain."""
import re
from collections import defaultdict
from datetime import datetime

from app.core import db
from app.core.analytics import engagement_rate, summarize

LONG_SECONDS = 180
MIN_GROUP = 2
STOP = {"the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "are", "was", "for", "with", "why",
        "how", "what", "this", "that", "it", "you", "your", "from", "at", "by", "as", "be", "do", "does"}


def _parse(value):
    try:
        d = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return d.replace(tzinfo=None) if d.tzinfo else d


def video_format(video) -> str:
    return "long" if (video.get("duration") or 0) >= LONG_SECONDS else "short"


def video_metrics(video, now=None) -> dict:
    now = now or datetime.now()
    views = video.get("views") or 0
    likes = video.get("likes") or 0
    comments = video.get("comments") or 0
    published = _parse(video.get("published_at"))
    days = max((now - published).total_seconds() / 86400, 1.0) if published else None
    return {
        "id": video["id"], "title": video.get("title") or video.get("topic") or "",
        "channel_id": video.get("channel_id"), "language": video.get("language") or "",
        "format": video_format(video), "views": views, "likes": likes, "comments": comments,
        "engagement": engagement_rate(views, likes, comments),
        "views_per_day": round(views / days, 2) if days else None,
        "published_at": video.get("published_at"), "hour": published.hour if published else None,
        "privacy": video.get("privacy"),
    }


def add_scores(rows) -> list:
    """0-100: views/din ke hisaab se baqi videos ke muqable rank. Ek video ho to 50."""
    key = lambda r: (r["views_per_day"] if r["views_per_day"] is not None else r["views"])
    ordered = sorted(rows, key=key)
    n = len(ordered)
    for i, r in enumerate(ordered):
        r["score"] = 50 if n == 1 else round(100 * i / (n - 1))
    return sorted(rows, key=lambda r: r["score"], reverse=True)


def group_by(rows, field) -> list:
    groups = defaultdict(list)
    for r in rows:
        value = r.get(field)
        if value is not None and value != "":
            groups[value].append(r)
    out = []
    for value, items in groups.items():
        out.append({
            "key": value, "videos": len(items),
            "avg_views": round(sum(x["views"] for x in items) / len(items), 1),
            "avg_engagement": round(sum(x["engagement"] for x in items) / len(items), 4),
        })
    return sorted(out, key=lambda g: g["avg_views"], reverse=True)


def title_words(rows, limit=8) -> list:
    """Aise lafz jo kam az kam 2 titles mein hon, avg views ke hisaab se."""
    seen = defaultdict(list)
    for r in rows:
        for w in set(re.findall(r"[^\W\d_]{3,}", r["title"].lower())):
            if w not in STOP:
                seen[w].append(r["views"])
    out = [{"word": w, "videos": len(v), "avg_views": round(sum(v) / len(v), 1)}
           for w, v in seen.items() if len(v) >= MIN_GROUP]
    return sorted(out, key=lambda x: x["avg_views"], reverse=True)[:limit]


def make_insights(rows, by_language, by_format, by_hour) -> list:
    if not rows:
        return ["Abhi stats wali koi published video nahi."]
    if sum(r["views"] for r in rows) == 0:
        return ["Sab videos ke views 0 hain (private videos ya stats refresh nahi hue). Pehle Analytics page par Stats refresh karein."]
    tips = []
    if len(rows) < 5:
        tips.append(f"Sirf {len(rows)} videos ka data hai, nateeje pakke nahi.")
    for label, groups in (("Language", by_language), ("Format", by_format)):
        ok = [g for g in groups if g["videos"] >= MIN_GROUP]
        if len(ok) >= 2 and ok[0]["avg_views"] > ok[1]["avg_views"]:
            tips.append(f"{label}: '{ok[0]['key']}' ke average views behtar hain ({ok[0]['avg_views']:g} vs {ok[1]['avg_views']:g}).")
    ok = [g for g in by_hour if g["videos"] >= MIN_GROUP]
    if ok:
        tips.append(f"Sab se behtar publish ghanta: {int(ok[0]['key']):02d}:00 (avg views {ok[0]['avg_views']:g}).")
    low = [r for r in rows if r["views"] > 0 and r["engagement"] < 0.01]
    if low:
        tips.append(f"{len(low)} videos ki engagement 1% se kam hai, hook aur title dobara dekhein.")
    return tips or ["Abhi koi wazeh pattern nahi mila."]


def build_report(db_path, now=None, limit=500) -> dict:
    videos = [v for v in db.list_videos(db_path, "published", None, limit) if v.get("views") is not None]
    rows = add_scores([video_metrics(v, now) for v in videos])
    by_language, by_format = group_by(rows, "language"), group_by(rows, "format")
    by_channel, by_hour = group_by(rows, "channel_id"), group_by(rows, "hour")
    return {
        "summary": summarize(videos), "videos": rows, "by_language": by_language, "by_format": by_format,
        "by_channel": by_channel, "by_hour": by_hour, "title_words": title_words(rows),
        "insights": make_insights(rows, by_language, by_format, by_hour),
        "note": "Views, likes, comments aur views/din. Retention aur CTR is step mein nahi.",
    }


def compare(db_path, a_id, b_id, now=None):
    """Do videos ka muqabla. Koi na mile to None."""
    a, b = db.get_video(db_path, a_id), db.get_video(db_path, b_id)
    if not a or not b:
        return None
    ma, mb = video_metrics(a, now), video_metrics(b, now)
    diff = {k: (ma[k] - mb[k]) if ma[k] is not None and mb[k] is not None else None
            for k in ("views", "likes", "comments", "engagement", "views_per_day")}
    return {"a": ma, "b": mb, "diff_a_minus_b": diff}
