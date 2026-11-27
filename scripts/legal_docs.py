"""Task 113: legal templates, data export aur delete.

Usage:
  python -m scripts.legal_docs write [--out docs/legal] [--owner NAME] [--contact EMAIL]
  python -m scripts.legal_docs export [--db data/app.db] [--out output/data_export.json] [--user ID]
  python -m scripts.legal_docs delete --user ID [--db data/app.db] [--yes]   (--yes ke baghair sirf ginti)
"""
from __future__ import annotations

import argparse

from app.services import legal_docs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Legal templates, data export aur delete")
    sub = ap.add_subparsers(dest="cmd")
    w = sub.add_parser("write")
    w.add_argument("--out", default="docs/legal")
    w.add_argument("--owner", default="[OWNER NAME]")
    w.add_argument("--contact", default="[CONTACT EMAIL]")
    e = sub.add_parser("export")
    e.add_argument("--db", default="data/app.db")
    e.add_argument("--out", default="output/data_export.json")
    e.add_argument("--user")
    d = sub.add_parser("delete")
    d.add_argument("--db", default="data/app.db")
    d.add_argument("--user", required=True)
    d.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd is None:
        a = ap.parse_args(["write"])

    if a.cmd == "write":
        for p in legal_docs.write_all(a.out, a.owner, a.contact):
            print("Likha:", p)
    elif a.cmd == "export":
        counts = legal_docs.export_data(a.db, a.out, a.user)
        print("Export ho gaya:", a.out)
        for t, n in counts.items():
            print("  %s: %d" % (t, n))
        print("Tokens aur secrets shamil nahi.")
    elif a.cmd == "delete":
        counts = legal_docs.delete_user_data(a.db, a.user, dry_run=not a.yes)
        print("Delete ho gaya:" if a.yes else "DRY RUN (kuch nahi hata):")
        for t, n in counts.items():
            print("  %s: %d rows" % (t, n))
        if not a.yes:
            print("Asli delete ke liye --yes lagayen. Pehle data/ ka backup lein.")
        print("Note: run folders (output/runs) is script se nahi hatte.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())