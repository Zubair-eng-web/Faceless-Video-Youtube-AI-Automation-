"""Sirf Sindhi awaaz (bina video). 1 emotion + 1 plan + har sher par 1 TTS request.
Usage: python -m scripts.try_sindhi_style poem.txt --original [--gender female|male] [--style tarannum|spoken]"""
import argparse
import os
from datetime import datetime
from pathlib import Path

from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_sindhi as sd
from app.services import shayari_text as text_mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--gender", default="female", choices=["female", "male"])
    ap.add_argument("--style", default="tarannum", choices=["tarannum", "spoken"])
    ap.add_argument("--original", action="store_true", help="Ye meri apni likhi shayari hai")
    a = ap.parse_args()
    text = Path(a.file).read_text(encoding="utf-8").strip()
    if len(text) < 5:
        raise SystemExit("File khali hai")
    det = text_mod.detect_language(text)
    if det["script"] != "arabic":
        raise SystemExit("File mein Sindhi (Arabic script) text nahi hai, pehle 40 harf: %r. Asli sher save karein." % text[:40])
    poem = text_mod.build_poem(text, "Sindhi", {"type": "original", "confirmed_original": a.original})
    text_mod.assert_ready(poem)
    out = Path("output/sindhi_style") / datetime.now().strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    analysis = emo.analyze_poem(poem, run_dir=str(out))
    plan = sd.make_plan(poem, analysis, run_dir=out)
    print("Emotion:", analysis["overall_emotion"], "| plan source:", plan["units"][0]["source"], plan.get("warning", ""))
    for u in plan["units"]:
        print(" sher %d | %s | pause %.1fs | zor: %s | %s" % (u["index"], u["pace"], u["pause_after"],
                                                         u["emphasis"], u["pitch_shape"]))
    vo = sd.build_sindhi_voiceover(poem, analysis, out / "audio", plan=plan, gender=a.gender, style=a.style)
    print("Awaaz:", vo.path, "| %.1fs | %s" % (vo.duration, vo.voice))
    os.startfile(os.path.abspath(vo.path))


if __name__ == "__main__":
    main()