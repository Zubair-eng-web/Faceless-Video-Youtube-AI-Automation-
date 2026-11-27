"""Task 109: AI draft, qafiya/radeef jaanch aur pronunciation test.

Usage:
  python -m scripts.shayari_draft draft "topic" [--language Urdu|English] [--couplets 4]
                                  [--emotion X] [--radeef X] [--qafiya X] [--save]   (1 Gemini request)
  python -m scripts.shayari_draft rhyme <file.txt> [--mode ghazal|all]                  (Gemini nahi)
  python -m scripts.shayari_draft say "text" [--language Urdu|English] [--out file.mp3] (Edge TTS, free)
"""
from __future__ import annotations

import argparse
import sys

from app.services import shayari_core as core
from app.services import shayari_draft as sd


def print_rhyme(rep) -> None:
    print("Rhyme (%s mode): %s" % (rep["mode"], rep["summary"]))
    for i in rep["issues"]:
        print("  Line %d: %s" % (i["line"], i["message"]))
    for b in rep["balance"]:
        print("  Line %d: %s" % (b["line"], b["message"]))


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="Shayari AI draft")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draft")
    d.add_argument("topic")
    d.add_argument("--language", default="Urdu")
    d.add_argument("--couplets", type=int, default=4)
    d.add_argument("--emotion", default="")
    d.add_argument("--radeef", default="")
    d.add_argument("--qafiya", default="")
    d.add_argument("--save", action="store_true")
    r = sub.add_parser("rhyme")
    r.add_argument("file")
    r.add_argument("--mode", default="ghazal", choices=sd.RHYME_MODES)
    s = sub.add_parser("say")
    s.add_argument("text")
    s.add_argument("--language", default="Urdu")
    s.add_argument("--out", default="output/shayari_preview/pronounce.mp3")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "draft":
            dr = sd.generate_draft(a.topic, a.language, a.couplets, a.emotion, a.radeef, a.qafiya)
            print(dr["title"])
            print(dr["text"])
            print()
            print_rhyme(dr["rhyme"])
            for w in dr["warnings"]:
                print("Dhyan:", w)
            print(dr["notice"])
            if a.save:
                print("Save hua:", sd.save_draft(dr))
            return 0
        if a.cmd == "rhyme":
            with open(a.file, encoding="utf-8") as fh:
                rep = sd.analyze_rhyme(fh.read(), a.mode)
            print_rhyme(rep)
            return 0 if rep["ok"] else 1
        prev = sd.pronounce_preview(a.text, a.language)
        print("Bolne wala text:", prev["spoken_text"])
        print("Audio:", sd.synthesize_preview(prev["spoken_text"], a.language, a.out))
        return 0
    except (sd.DraftError, core.ShayariError, OSError) as exc:
        print("Error:", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())