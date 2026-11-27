"""Kai channels ki tayari: python -m scripts.channels_report [--connect-missing]"""
import argparse

from app.core import db
from app.core.config import settings
from app.services.youtube import YouTubeAuthError, authorize, is_connected

UPLOAD_COST = 1600
DAILY_QUOTA = 10000


def summarize(channels, connected, upload_limit=5, quota=DAILY_QUOTA, cost=UPLOAD_COST):
    rows = []
    planned = 0
    for c in channels:
        n = int(c.get("daily_videos") or 0)
        planned += n
        rows.append({
            "id": c["id"],
            "name": c.get("name", ""),
            "connected": bool(connected(c["id"])),
            "daily_videos": n,
            "produce_at": c.get("produce_at") or "-",
        })
    max_uploads = quota // cost
    return {
        "rows": rows,
        "planned": planned,
        "quota_uploads": max_uploads,
        "upload_limit": upload_limit,
        "missing": [r["id"] for r in rows if not r["connected"]],
        "over_quota": planned > max_uploads,
        "over_limit": planned > upload_limit,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--connect-missing", action="store_true")
    args = parser.parse_args()

    db.init_db(settings.db_path)
    channels = db.list_channels(settings.db_path)
    if not channels:
        print("Koi channel nahi. Dashboard ke Channels page se banayen.")
        return
    limit = getattr(settings, "daily_upload_limit", 5)
    rep = summarize(channels, is_connected, upload_limit=limit)

    for r in rep["rows"]:
        state = "CONNECTED" if r["connected"] else "connect nahi"
        print(f"id {r['id']:>3} | {r['name'][:28]:<28} | {state:<12} | daily {r['daily_videos']} | {r['produce_at']}")
    print()
    print(f"Channels: {len(rep['rows'])}, connect nahi: {len(rep['missing'])}")
    print(f"Roz ki plan ki videos: {rep['planned']}")
    print(f"YouTube quota se roz ki uploads (sab channels mila kar): {rep['quota_uploads']}")
    print(f"DAILY_UPLOAD_LIMIT: {rep['upload_limit']}")
    if rep["over_quota"]:
        print("WARNING: plan YouTube quota se zyada hai, kuch uploads fail ho jayengi.")
    if rep["over_limit"]:
        print("WARNING: plan DAILY_UPLOAD_LIMIT se zyada hai.")

    if args.connect_missing and rep["missing"]:
        by_id = {c["id"]: c for c in channels}
        for cid in rep["missing"]:
            print(f"\nChannel '{by_id[cid]['name']}' connect ho raha hai. Login mein wohi YouTube channel chunein.")
            try:
                authorize(cid)
                print("Connect ho gaya.")
            except YouTubeAuthError as exc:
                print("Error:", exc)
            except KeyboardInterrupt:
                print("Rok diya gaya.")
                break


if __name__ == "__main__":
    main()
