"""Task 111: asset library search aur storage usage (kuch nahi badalta).

Usage:
  python -m scripts.asset_index usage
  python -m scripts.asset_index search [text] [--kind video|image|audio|other]
                                       [--source library|run|music] [--licensed | --unlicensed] [--limit 30]
"""
from __future__ import annotations

import argparse

from app.services import asset_index as ai


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Asset library index")
    ap.add_argument("--output", default="output")
    ap.add_argument("--music", default="assets/music")
    ap.add_argument("--db", default="data/app.db")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("usage")
    s = sub.add_parser("search")
    s.add_argument("text", nargs="?", default="")
    s.add_argument("--kind")
    s.add_argument("--source")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--licensed", action="store_true")
    g.add_argument("--unlicensed", action="store_true")
    s.add_argument("--limit", type=int, default=30)
    a = ap.parse_args(argv)

    items = ai.build_index(a.output, a.music, a.db)
    if a.cmd == "search":
        lic = True if a.licensed else (False if a.unlicensed else None)
        found = ai.search(items, a.text, a.kind, a.source, lic, a.limit)
        for it in found:
            print("[%s/%s] %s  (%s)  license: %s" % (it["source"], it["kind"], it["name"],
                                                     ai.human_size(it["size"]), it["license"]))
            print("    " + it["path"])
        print("%d mile (index mein kul %d)." % (len(found), len(items)))
    else:
        u = ai.storage_usage(items)
        print("Kul assets: %d, size: %s" % (u["count"], u["human"]))
        for title, d in (("Qism", u["by_kind"]), ("Source", u["by_source"])):
            for k, v in sorted(d.items()):
                print("  %s %s: %d files, %s" % (title, k, v["count"], ai.human_size(v["bytes"])))
        print("Bina license wale: %d" % u["unlicensed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())