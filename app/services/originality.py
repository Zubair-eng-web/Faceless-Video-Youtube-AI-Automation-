"""Gemini se script ki originality ki jaanch (Task 80, hissa 2). Sirf warning, block nahi."""
import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from app.services import compliance

MAX_CHARS = 12000
FILE_NAME = "originality.json"
SYSTEM = (
    "Tum YouTube content ke editor ho. Script parakho ke us mein apna angle, tajziya, raaye ya naya nuqta hai, "
    "ya wo sirf Wikipedia jaisa aam summary hai jo bohat se channels dohrate hain. Sakht lekin munsif raho."
)


class OriginalityDraft(BaseModel):
    score: int
    has_own_angle: bool
    is_generic_summary: bool
    strengths: list[str]
    weaknesses: list[str]
    suggestions: list[str]


def min_score() -> int:
    try:
        return int(float(compliance.env_value("ORIGINALITY_MIN_SCORE", "6")))
    except ValueError:
        return 6


def build_prompt(topic, text: str) -> str:
    return (
        f"Topic: {topic or '-'}\n\n"
        "Neeche video ka script hai. Is ko 1 se 10 ka score do (10 = bohat unique, apna angle aur tajziya; "
        "1 = aam dohraya hua summary). Batao: has_own_angle, is_generic_summary, strengths, weaknesses, "
        "aur suggestions (script ko zyada original banane ke 3 amli tareeqe).\n\n"
        f"SCRIPT:\n{text[:MAX_CHARS]}"
    )


def check_originality(video, gemini, now=datetime.now) -> dict:
    run_dir = video["run_dir"]
    text = compliance.script_text(run_dir)
    if not text:
        raise ValueError("Is video ka script nahi mila (long_script.json ya storyboard.json)")
    draft = gemini.generate_json(build_prompt(video["topic"], text), OriginalityDraft,
                                 system=SYSTEM, temperature=0.2)
    score = max(1, min(10, int(draft.score)))
    weak = score < min_score() or bool(draft.is_generic_summary)
    report = {
        "score": score,
        "verdict": "weak" if weak else "ok",
        "has_own_angle": bool(draft.has_own_angle),
        "is_generic_summary": bool(draft.is_generic_summary),
        "strengths": list(draft.strengths)[:5],
        "weaknesses": list(draft.weaknesses)[:5],
        "suggestions": list(draft.suggestions)[:5],
        "min_score": min_score(),
        "checked_at": now().replace(microsecond=0).isoformat(),
    }
    (Path(run_dir) / FILE_NAME).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def load_report(run_dir):
    try:
        return json.loads((Path(run_dir) / FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None