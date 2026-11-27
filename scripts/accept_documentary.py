"""Step 119: Documentary live acceptance. Asli Gemini + Edge TTS + Pixabay chahiye.
Usage: python -m scripts.accept_documentary "topic" [--template science] [--minutes 5] [--language English] [--run folder]
Dobara chalane par wahi --run folder do, resume hoga."""
import argparse
import json
import re
import time
from pathlib import Path

from app.services import documentary as dc
from app.services import long_pipeline as lp

ROOT = Path(__file__).resolve().parent.parent
REPORT = "documentary_acceptance.json"


def load(run, name):
    f = Path(run) / name
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        return {}


def evaluate(run, video_path, minutes, error=None):
    qa = load(run, "long_quality.json")
    pkg = load(run, "long_package.json")
    src = load(run, dc.SOURCES_FILE)
    render = load(run, "render/render_report.json")
    errors = [i for i in qa.get("issues", []) if i.get("level") == "error"]
    dur = float(render.get("actual_seconds") or 0)
    vp = Path(video_path) if video_path else None
    checks = {
        "pipeline_completed": error is None,
        "video_exists": bool(vp and vp.is_file() and vp.stat().st_size > 0),
        "size_1920x1080": (render.get("width"), render.get("height")) == (1920, 1080),
        "duration_reasonable": dur >= minutes * 60 * 0.6,
        "qa_zero_errors": error is None and not errors,
        "sources_report": bool(src.get("available")),
        "has_source_links": len(src.get("links", [])) > 0,
        "seo_ready": bool(pkg.get("title")) and bool(pkg.get("description")),
        "chapters_present": len(pkg.get("chapters", [])) >= 2,
    }
    return {"checks": checks, "passed": all(checks.values()), "video_seconds": dur,
            "qa_errors": len(errors), "sources": len(src.get("links", [])),
            "publishers": len(src.get("publishers", [])), "grounded": bool(src.get("grounded")), "warnings": src.get("warnings", [])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--template", default="science")
    ap.add_argument("--minutes", type=float, default=5.0)
    ap.add_argument("--language", default="English")
    ap.add_argument("--run", default=None)
    a = ap.parse_args()
    template = dc.normalize_template(a.template)
    slug = re.sub(r"[^a-z0-9]+", "_", a.topic.lower()).strip("_")[:30] or "doc"
    run = Path(a.run) if a.run else ROOT / "output" / "acceptance" / f"documentary_{slug}"
    run.mkdir(parents=True, exist_ok=True)
    began = time.time()
    error, result = None, None
    try:
        result = lp.default_long_runner(topic=a.topic, language=a.language, minutes=a.minutes, voice=None,
                                        run_dir=str(run), style=dc.style_for(template), transition=0.4)
        dc.save_sources(run)
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    video = getattr(result, "video_path", None)
    rep = evaluate(run, video, a.minutes, error)
    rep.update(topic=a.topic, template=template, run_dir=str(run), error=error,
               runtime_minutes=round((time.time() - began) / 60, 1))
    (run / REPORT).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== DOCUMENTARY ACCEPTANCE ===")
    for k, v in rep["checks"].items():
        print(f"  [{'OK' if v else 'FAIL'}] {k}")
    print(f"Runtime: {rep['runtime_minutes']} min | Video: {rep['video_seconds']:.0f}s | Sources: {rep['sources']}")
    if error:
        print("Error:", error, "\nDobara chalane par resume: --run", run)
    print("Report:", run / REPORT)


if __name__ == "__main__":
    main()
