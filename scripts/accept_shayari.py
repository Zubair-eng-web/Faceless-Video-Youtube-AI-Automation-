"""Task 96 acceptance: asli Shayari Short + report. Usage:
python -m scripts.accept_shayari samples\poem_urdu.txt --language Urdu --original [--resume RUN_DIR]"""
import argparse
from pathlib import Path

import httpx

from app.core.config import settings
from app.services import shayari_checklist, shayari_core as core, shayari_ledger as ledger
from app.services.shayari_pipeline import run_shayari_pipeline

FILES = ["shayari_poem.json", "shayari_analysis.json", "storyboard.json", "shayari_scenes.json", "clips.json",
         "shayari_music.json", "captions.ass", "seo.json", "thumbnail.jpg", "quality.json", "shayari_similarity.json",
         "shayari_ledger.json", "result.json"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--language")
    ap.add_argument("--gender", default="female", choices=["female", "male"])
    ap.add_argument("--style", default="tarannum", choices=["tarannum", "spoken"])
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--resume")
    ap.add_argument("--stop-after")
    ap.add_argument("--recording")
    ap.add_argument("--i-own-recording", action="store_true")
    a = ap.parse_args()
    core.require_enabled()
    text = Path(a.file).read_text(encoding="utf-8")
    rights = {"type": "original", "confirmed_original": a.original}
    with httpx.Client(timeout=60) as http:
        r = run_shayari_pipeline(text, language=a.language, rights=rights, http=http, db_path=settings.db_path,
                                 gender=a.gender, style=a.style, resume_dir=a.resume, stop_after=a.stop_after,
                                 recording=a.recording, recording_confirmed=a.i_own_recording)
    run = Path(r.run_dir)
    print("\n=== ACCEPTANCE REPORT ===")
    print("Run folder:", run)
    print("Status    :", r.status, "| title:", r.title, "| %.1fs" % r.duration)
    print("\nFiles:")
    for f in FILES:
        print("  %-26s %s" % (f, "OK" if (run / f).exists() else "MISSING"))
    print("  video.mp4 / music wav     %s / %s" % ("OK" if Path(r.video_path).exists() else "MISSING",
          "OK" if (run / "music" / "shayari_music.wav").exists() else "MISSING"))
    print("\nQuality: %d error, %d warning" % (len(r.quality.errors), len(r.quality.warnings)))
    for i in r.quality.issues:
        print("  -", i.level, i.code, i.message)
    s = ledger.summary(settings.db_path, run_dir=str(run))
    print("\nLedger: %d assets %s" % (s["total"], s["by_type"]))
    print("  license saaf nahi (awaaz ka UNVERIFIED aana normal hai):", s["unlicensed"])
    c = shayari_checklist.build_checklist(settings.db_path, str(run))
    print("\nChecklist ok:", c["ok"], "(manual ticks baqi hon to False normal hai)")
    for w in c["warnings"]:
        print("  warning:", w)


if __name__ == "__main__":
    main()