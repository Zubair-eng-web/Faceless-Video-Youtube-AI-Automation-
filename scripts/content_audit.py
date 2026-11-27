"""Content audit: python -m scripts.content_audit. Music, duplicate titles aur har video ki report."""
import json
import re
from pathlib import Path

from app.core import db
from app.core.config import BASE_DIR, settings
from app.services.music import MOODS, list_tracks

BAD_KEYS = ("issues", "problems", "flagged", "errors")
HASH_NAME = re.compile(r"^[0-9a-f]{32}$")


def music_report(music_dir, create_license=True) -> dict:
    root = Path(music_dir)
    tracks = list_tracks(root)
    flat = [p for v in tracks.values() for p in v]
    counts = {m: len(tracks.get(m, [])) for m in MOODS}
    counts["any"] = len(tracks.get("any", []))

    by_size = {}
    for p in flat:
        by_size.setdefault(p.stat().st_size, []).append(p.relative_to(root).as_posix())
    duplicates = [names for names in by_size.values() if len(names) > 1]
    hash_named = sorted({p.name for p in flat if HASH_NAME.match(p.stem.lower())})

    lic = root / "LICENSES.md"
    created = False
    unlisted = []
    if lic.is_file():
        text = lic.read_text(encoding="utf-8", errors="ignore").lower()
        unlisted = sorted({p.name for p in flat if p.name.lower() not in text})
    elif create_license and flat:
        rows = "\n".join(f"| {n} |  |  |  |" for n in sorted({p.name for p in flat}))
        lic.write_text("# Music licenses\n\nHar track ka source, license aur credit ki zaroorat yahan likhein.\n\n"
                       "| Track | Source | License | Credit zaroori? |\n|---|---|---|---|\n" + rows + "\n",
                       encoding="utf-8", newline="\n")
        created = True
    return {"total": len(flat), "counts": counts, "duplicates": duplicates,
            "hash_named": hash_named, "unlisted": unlisted, "license_created": created}


def summarize(obj):
    """JSON ka chhota khulasa aur flag (issues/problems/flagged/errors khali na hon to True)."""
    if not isinstance(obj, dict):
        return "-", False
    parts, flagged = [], False
    for k, v in obj.items():
        if isinstance(v, list):
            parts.append(f"{k}={len(v)}")
            if k in BAD_KEYS and v:
                flagged = True
        elif isinstance(v, (bool, int, float)) or (isinstance(v, str) and len(v) <= 20):
            parts.append(f"{k}={v}")
    return ", ".join(parts[:6]) or "-", flagged


def find_duplicate_titles(videos) -> dict:
    seen = {}
    for v in videos:
        title = (v.get("title") or "").strip().lower()
        if title:
            seen.setdefault(title, []).append(v["id"])
    return {t: ids for t, ids in seen.items() if len(ids) > 1}


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else None
    except (OSError, ValueError):
        return None


def video_verdict(v, dup_ids) -> tuple[str, str, bool]:
    quality = json.loads(v["quality_json"]) if v.get("quality_json") else None
    fact = load_json(Path(v["run_dir"]) / "fact_check.json") if v.get("run_dir") else None
    q_text, q_flag = summarize(quality)
    f_text, f_flag = summarize(fact)
    reasons = []
    if q_flag:
        reasons.append("quality issues")
    if f_flag:
        reasons.append("fact-check issues")
    if v["id"] in dup_ids:
        reasons.append("title dohra")
    if v["status"] == "needs_review":
        reasons.append("needs_review")
    if not v.get("seo_json"):
        reasons.append("SEO nahi")
    detail = f"quality: {q_text} | fact: {f_text if fact else 'nahi'}"
    return ("CHECK" if reasons else "OK"), detail + (f" -> {', '.join(reasons)}" if reasons else ""), bool(reasons)


def main():
    music_dir = getattr(settings, "music_dir", None) or BASE_DIR / "assets" / "music"
    m = music_report(music_dir)
    print("=== MUSIC ===")
    print(f"Total tracks: {m['total']} | moods: {m['counts']}")
    for mood in MOODS:
        if m["counts"][mood] == 0:
            print(f"[WARN] {mood}: koi track nahi (any wale istemal honge)")
    for names in m["duplicates"]:
        print("[WARN] Shayad duplicate (size barabar):", " | ".join(names))
    if m["hash_named"]:
        print(f"[WARN] {len(m['hash_named'])} track ka naam hash hai, source/license naam se pata nahi:")
        for n in m["hash_named"]:
            print("       -", n)
    if m["license_created"]:
        print("[INFO] assets/music/LICENSES.md ka template ban gaya: har track ka source aur license bharein")
    elif m["unlisted"]:
        print(f"[WARN] LICENSES.md mein {len(m['unlisted'])} track ka zikr nahi:", ", ".join(m["unlisted"][:8]))
    elif m["total"]:
        print("[OK] Har track LICENSES.md mein likha hai")

    path = settings.db_path
    db.init_db(path)
    videos = db.list_videos(path, None, None, 200)
    dups = find_duplicate_titles(videos)
    dup_ids = {i for ids in dups.values() for i in ids}
    print("\n=== VIDEOS ===")
    for title, ids in dups.items():
        print(f"[WARN] Title dohra hua {ids}: {title}")
    ok = check = 0
    for v in sorted(videos, key=lambda x: x["id"]):
        if v["status"] == "failed":
            print(f"#{v['id']:<3} failed       {(v.get('error') or '')[:90]}")
            continue
        level, detail, flagged = video_verdict(v, dup_ids)
        ok += not flagged
        check += flagged
        print(f"#{v['id']:<3} {v['status']:<12} [{level}] {(v.get('title') or v['topic'] or '')[:50]}")
        print(f"      {detail}")
    print(f"\nNatija: {ok} OK, {check} dekhni hain (approve se pehle CHECK wali khud dekhein)")


if __name__ == "__main__":
    main()
