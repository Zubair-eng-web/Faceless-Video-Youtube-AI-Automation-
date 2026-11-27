"""Script & Storyboard Intelligence: local checks + optional Gemini annotation.
storyboard.json ko sirf padhta hai; annotation storyboard_intel.json mein save hoti hai."""
import json
import re
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

MAX_WORDS = 45
MAX_WPS = 4.5
NEAR_DUP = 0.7


class SceneNote(BaseModel):
    number: int
    character: str
    emotion: str
    camera: str


class IntelNotes(BaseModel):
    scenes: list[SceneNote]
    continuity_notes: list[str]


def load_storyboard(run_dir):
    if not run_dir:
        return None
    f = Path(run_dir) / "storyboard.json"
    try:
        data = json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else None
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("scenes"), list) else None


def _words(text):
    return re.findall(r"\w+", (text or "").lower())


def _issue(level, code, scene, message):
    return {"level": level, "code": code, "scene": scene, "message": message}


def analyze(board: dict) -> dict:
    scenes = [s for s in board.get("scenes", []) if isinstance(s, dict)]
    issues = []
    nums = [s.get("number") for s in scenes]
    if nums != list(range(1, len(scenes) + 1)):
        issues.append(_issue("error", "numbering", None, "Scene numbers 1..N tarteeb mein nahi hain"))
    toks = {}
    for s in scenes:
        n = s.get("number")
        w = _words(s.get("narration"))
        toks[n] = w
        if not w:
            issues.append(_issue("error", "empty_scene", n, f"Scene {n} ki narration khali hai"))
            continue
        if len(w) > MAX_WORDS:
            issues.append(_issue("warning", "long_scene", n, f"Scene {n}: {len(w)} lafz, bohat lamba"))
        dur = float(s.get("duration") or 0)
        if dur <= 0:
            issues.append(_issue("error", "bad_duration", n, f"Scene {n} ka duration sahi nahi"))
        elif len(w) / dur > MAX_WPS:
            issues.append(_issue("warning", "fast_pace", n, f"Scene {n}: {len(w) / dur:.1f} lafz/second, tez hai"))
    ids = [s.get("number") for s in scenes]
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = toks.get(ids[i], []), toks.get(ids[j], [])
            if len(a) < 4 or len(b) < 4:
                continue
            if a == b:
                issues.append(_issue("error", "duplicate_dialogue", ids[j], f"Scene {ids[j]} ki narration scene {ids[i]} jaisi hai"))
                continue
            sa, sb = set(a), set(b)
            if len(sa & sb) / len(sa | sb) >= NEAR_DUP:
                issues.append(_issue("warning", "repetition", ids[j], f"Scene {ids[j]} scene {ids[i]} se bohat milti hai"))
    firsts = [(toks.get(n) or [""])[0] for n in ids]
    for k in range(len(firsts) - 2):
        if firsts[k] and firsts[k] == firsts[k + 1] == firsts[k + 2]:
            issues.append(_issue("warning", "repetitive_opening", ids[k + 2], f"Scenes {ids[k]}-{ids[k + 2]} ek hi lafz se shuru hote hain"))
    seen = {}
    for s in scenes:
        q = " ".join(_words(s.get("search_query")))
        if q:
            seen.setdefault(q, []).append(s.get("number"))
    for q, lst in seen.items():
        if len(lst) > 1:
            issues.append(_issue("warning", "duplicate_visual", lst[-1], f"Scenes {lst} ki clip query same hai: '{q}'"))
    errors = sum(1 for i in issues if i["level"] == "error")
    score = max(0, 100 - 10 * errors - 3 * (len(issues) - errors))
    return {"title": board.get("title"), "hook": board.get("hook"), "language": board.get("language"),
            "scenes": scenes, "issues": issues, "errors": errors, "warnings": len(issues) - errors,
            "score": score, "passed": errors == 0}


def annotate(run_dir, client) -> dict:
    """1 Gemini request: character, emotion, camera, continuity notes. storyboard.json nahi badalta."""
    board = load_storyboard(run_dir)
    if board is None:
        raise FileNotFoundError("storyboard.json nahi mila")
    lines = "\n".join(f"{s.get('number')}. {s.get('narration')} | visual: {s.get('visual_description')}"
                      for s in board["scenes"])
    prompt = (f"Short video script ({board.get('language', 'English')}). For every scene give: character "
              "(who speaks or is on screen, e.g. Narrator), emotion (one word, English), camera direction "
              "(short, English, e.g. slow zoom in). Also list continuity_notes: contradictions, repeated facts or "
              "jumps between scenes (empty list if none). Do not rewrite the script. Keep scene numbers.\n\n" + lines)
    notes = client.generate_json(prompt, IntelNotes, system="You are a careful video script editor.", temperature=0.3)
    out = {"generated_at": datetime.now().isoformat(timespec="seconds"),
           "scenes": [n.model_dump() for n in notes.scenes], "continuity_notes": list(notes.continuity_notes)}
    (Path(run_dir) / "storyboard_intel.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def load_annotations(run_dir):
    f = Path(run_dir) / "storyboard_intel.json"
    try:
        return json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else None
    except (OSError, ValueError):
        return None