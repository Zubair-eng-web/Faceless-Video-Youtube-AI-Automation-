"""Live test: shayari file se poori Short. Usage: python -m scripts.try_shayari poem.txt --original [--language Urdu]"""
import argparse
from pathlib import Path

import httpx

from app.core.config import settings
from app.services import shayari_core as core
from app.services.shayari_pipeline import run_shayari_pipeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--language")
    ap.add_argument("--gender", default="female", choices=["female", "male"])
    ap.add_argument("--style", default="tarannum", choices=["tarannum", "spoken"])
    ap.add_argument("--title", default="")
    ap.add_argument("--original", action="store_true", help="Main tasdeeq karta hoon ke ye meri apni shayari hai")
    ap.add_argument("--poet", default="")
    args = ap.parse_args()
    core.require_enabled()
    rights = {"type": "original", "confirmed_original": args.original}
    if args.poet:
        rights["poet"] = args.poet
    text = Path(args.file).read_text(encoding="utf-8")
    with httpx.Client(timeout=60) as http:
        r = run_shayari_pipeline(text, language=args.language, rights=rights, title=args.title, gender=args.gender, style=args.style, http=http,
                                 db_path=settings.db_path)
    print("Run folder:", r.run_dir)
    print("Status    :", r.status, "| title:", r.title, "| %.1fs" % r.duration)
    for i in r.quality.issues:
        print(" -", i.level, i.code, i.message)


if __name__ == "__main__":
    main()