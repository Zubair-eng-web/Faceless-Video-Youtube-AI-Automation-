"""Gemini grounded check (Task 93): Google Search se dekhna ke shayari kisi maujooda kalaam se milti hai ya nahi.
Ye monetization ki guarantee nahi. Search fail ho to block nahi, sirf warning."""
import json
from datetime import datetime
from pathlib import Path

from app.services import shayari_core as core
from app.services import shayari_text as text_mod

REPORT_FILE = "shayari_grounded.json"
MAX_CHARS = 1500
VERDICTS = ("original", "similar", "likely_copy")
SYSTEM = (
    "You check whether a poem already exists as a published work. Use Google Search. Be honest about "
    "uncertainty and never invent a source. Do not reproduce the matched work's text."
)


def build_prompt(poem) -> str:
    return (
        "Language: %s\n\nPOEM:\n%s\n\n"
        "Search the web: is this poem (or most of it) already published by another poet, in a book, song or "
        "website? Reply with ONLY a JSON object with these fields:\n"
        '{"verdict": "original" | "similar" | "likely_copy", "confidence": 0-10, '
        '"matched_work": "title or empty", "matched_author": "name or empty", "explanation": "1-2 sentences"}\n'
        "Use likely_copy only if a search result clearly contains the same lines." % (
            poem.get("language", ""), poem.get("text", "")[:MAX_CHARS]))


def parse(text):
    text = (text or "").strip()
    i, j = text.find("{"), text.rfind("}")
    if i == -1 or j <= i:
        return None
    try:
        data = json.loads(text[i:j + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("verdict") else None


def check_grounded(run_dir, gemini=None, grounded_fn=None, now=datetime.now) -> dict:
    run = Path(run_dir)
    poem = text_mod.load_poem(run)
    if not isinstance(poem, dict):
        raise core.ShayariError("shayari_poem.json nahi mili")
    report = {"checked": False, "verdict": None, "confidence": 0, "matched_work": "", "matched_author": "",
              "explanation": "", "sources": [], "error": None,
              "checked_at": now().replace(microsecond=0).isoformat(),
              "note": "Ye jaanch monetization ki guarantee nahi."}
    try:
        if grounded_fn is None:
            from app.services.gemini_client import make_gemini_client
            from app.services.long_factcheck import make_grounded_fn
            grounded_fn = make_grounded_fn(gemini or make_gemini_client())
        text, sources = grounded_fn(build_prompt(poem))
        data = parse(text)
        if data is None:
            report["error"] = "Gemini ka jawab samajh nahi aaya"
        else:
            verdict = str(data.get("verdict")).strip().lower()
            if verdict not in VERDICTS:
                verdict = "similar"
            try:
                conf = max(0, min(10, int(data.get("confidence") or 0)))
            except (TypeError, ValueError):
                conf = 0
            report.update(checked=True, verdict=verdict, confidence=conf,
                          matched_work=" ".join(str(data.get("matched_work") or "").split())[:120],
                          matched_author=" ".join(str(data.get("matched_author") or "").split())[:80],
                          explanation=" ".join(str(data.get("explanation") or "").split())[:300],
                          sources=list(dict.fromkeys(sources or []))[:8])
    except Exception as exc:  # noqa: BLE001
        report["error"] = str(exc)[:160] or type(exc).__name__
    core.write_json(run / REPORT_FILE, report)
    return report


def load_report(run_dir):
    return core.read_json(Path(run_dir) / REPORT_FILE)


def evaluate(report, rights_type):
    """(blocking list, warnings list) checklist ke liye."""
    if not isinstance(report, dict):
        return [], ["grounded (web) check abhi nahi hua: python -m scripts.check_shayari_grounded <run folder>"]
    if not report.get("checked"):
        return [], ["grounded check chal nahi saka: %s" % (report.get("error") or "wajah maloom nahi")]
    verdict, conf = report.get("verdict"), report.get("confidence", 0)
    who = report.get("matched_work") or report.get("matched_author") or "kisi maujooda kalaam"
    if verdict == "likely_copy":
        msg = "web search ke mutabiq ye %s se milti hai (bharosa %s/10)" % (who, conf)
        if rights_type == "original":
            return ["grounded: " + msg + ", lekin rights 'original' hain"], []
        return [], ["grounded: " + msg + ", rights ka source dobara check karein"]
    if verdict == "similar":
        return [], ["grounded: %s se milti julti lag sakti hai (bharosa %s/10)" % (who, conf)]
    return [], []