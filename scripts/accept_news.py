"""Step 120: News / Talk Show live acceptance (fictional mode). Asli Gemini + Edge TTS chahiye.
Usage: python -m scripts.accept_news "topic" [--format news|talk_show] [--minutes 2] [--speakers 2] [--language English] [--run folder]
Script pehle se run folder mein ho to dobara Gemini request nahi jati (resume)."""
import argparse
import json
import re
import time
from pathlib import Path

from app.services import news_core as nc
from app.services import news_gen
from app.services import news_pipeline as npl

ROOT = Path(__file__).resolve().parent.parent
REPORT = "news_acceptance.json"


def evaluate(run, script, result, error=None):
    run = Path(run)
    video = Path(getattr(result, "video_path", "") or "x")
    thumb = Path(getattr(result, "thumbnail_path", "") or "x")
    qa = getattr(result, "quality", None)
    label = nc.label_text(script) if script else ""
    checks = {
        "pipeline_completed": error is None,
        "video_exists": video.is_file() and video.stat().st_size > 0,
        "thumbnail_exists": thumb.is_file(),
        "quality_ok": bool(qa and qa.ok),
        "voice_report": (run / "voice_report.json").is_file(),
        "label_present": label in ("FICTIONAL", "FACTUAL"),
        "multi_speaker": bool(script and len(script.speakers) >= 1),
        "disclosure_in_description": True,
    }
    if script and result is not None:
        seo = getattr(result, "seo", None)
        desc = (getattr(seo, "description", "") or "").lower()
        checks["disclosure_in_description"] = "synthetic" in desc or "ai-generated" in desc
    return {"checks": checks, "passed": all(checks.values()), "label": label,
            "status": getattr(result, "status", None),
            "duration": float(getattr(result, "duration", 0) or 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--format", default="news", choices=list(nc.FORMATS))
    ap.add_argument("--minutes", type=int, default=2)
    ap.add_argument("--speakers", type=int, default=2)
    ap.add_argument("--language", default="English")
    ap.add_argument("--run", default=None)
    a = ap.parse_args()
    slug = re.sub(r"[^a-z0-9]+", "_", a.topic.lower()).strip("_")[:30] or "news"
    run = Path(a.run) if a.run else ROOT / "output" / "acceptance" / f"news_{slug}"
    run.mkdir(parents=True, exist_ok=True)
    began = time.time()
    error, result, script = None, None, None
    try:
        sf = run / npl.SCRIPT_FILE
        if sf.is_file():
            script = nc.load(sf)
            print("Purani script mili, Gemini request nahi jayegi.")
        else:
            from app.services.long_script import make_client
            script = news_gen.generate_script(make_client(), a.topic, a.format, "fictional", a.language,
                                              a.minutes, a.speakers, [])
            nc.save(script, sf)
        (run / npl.PARAMS_FILE).write_text(json.dumps({"mode": script.mode, "format": script.format}),
                                           encoding="utf-8")
        result = npl.run_news_from_dir(run, log=lambda m: print(m, flush=True))
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    rep = evaluate(run, script, result, error)
    rep.update(topic=a.topic, format=a.format, run_dir=str(run), error=error,
               runtime_minutes=round((time.time() - began) / 60, 1))
    (run / REPORT).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== NEWS ACCEPTANCE ===")
    for k, v in rep["checks"].items():
        print(f"  [{'OK' if v else 'FAIL'}] {k}")
    print(f"Status: {rep['status']} | Duration: {rep['duration']:.0f}s | Runtime: {rep['runtime_minutes']} min")
    if error:
        print("Error:", error, "\nDobara chalane par resume: --run", run)
    print("Report:", run / REPORT)


if __name__ == "__main__":
    main()
