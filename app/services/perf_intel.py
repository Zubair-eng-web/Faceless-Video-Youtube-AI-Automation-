"""Content performance: overview, best topics, comparison. Sirf maujooda stats (views/likes/comments)
padhta hai; jo stats nahi aaye unhe 0 nahi mana jata. Retention/CTR yahan nahi (alag YouTube Analytics scope)."""


def _eng(views, likes, comments):
    if not views:
        return None
    return round(((likes or 0) + (comments or 0)) / views * 100, 2)


def _row(v):
    views = v.get("views")
    return {"id": v.get("id"), "title": v.get("title") or v.get("topic") or "", "topic": v.get("topic") or "",
            "language": v.get("language") or "", "channel_id": v.get("channel_id"),
            "privacy": v.get("privacy"), "published_at": v.get("published_at"), "stats_at": v.get("stats_at"),
            "views": views, "likes": v.get("likes"), "comments": v.get("comments"),
            "engagement": _eng(views, v.get("likes"), v.get("comments")), "measured": views is not None}


def _groups(rows, key):
    acc = {}
    for r in rows:
        if not r["measured"]:
            continue
        k = (r[key] or "-") if key != "topic" else (r["topic"] or r["title"] or "-").strip().lower()
        g = acc.setdefault(k, {"name": k, "videos": 0, "views": 0, "likes": 0, "comments": 0})
        g["videos"] += 1
        g["views"] += r["views"] or 0
        g["likes"] += r["likes"] or 0
        g["comments"] += r["comments"] or 0
    out = []
    for g in acc.values():
        g["avg_views"] = round(g["views"] / g["videos"], 1)
        out.append(g)
    return sorted(out, key=lambda x: x["avg_views"], reverse=True)


def build_overview(videos) -> dict:
    rows = [_row(v) for v in videos]
    measured = [r for r in rows if r["measured"]]
    views = sum(r["views"] or 0 for r in measured)
    likes = sum(r["likes"] or 0 for r in measured)
    comments = sum(r["comments"] or 0 for r in measured)
    private = len([r for r in rows if (r["privacy"] or "").lower() == "private"])
    notes = []
    if rows and not measured:
        notes.append("Abhi kisi video ke stats nahi aaye. Analytics page par Stats refresh karein.")
    if private:
        notes.append(f"{private} video(s) private hain; unke views aksar 0 ya kam hote hain.")
    return {"videos": len(rows), "measured": len(measured), "views": views, "likes": likes, "comments": comments,
            "engagement": _eng(views, likes, comments),
            "best": max(measured, key=lambda r: r["views"] or 0) if measured else None,
            "by_topic": _groups(rows, "topic")[:10], "by_language": _groups(rows, "language"),
            "by_channel": _groups(rows, "channel_id"), "rows": rows, "notes": notes,
            "unavailable": ["Retention", "Click-through rate (CTR)", "Channel growth (subscribers)"],
            "unavailable_reason": "Ye metrics YouTube Analytics API se aate hain (alag scope); abhi connect nahi."}


def compare(a: dict, b: dict) -> dict:
    ra, rb = _row(a), _row(b)
    diff = {}
    for k in ("views", "likes", "comments", "engagement"):
        diff[k] = None if ra[k] is None or rb[k] is None else round(rb[k] - ra[k], 2)
    return {"a": ra, "b": rb, "diff_b_minus_a": diff,
            "complete": ra["measured"] and rb["measured"]}