"""Emotion aur matlab ka tajziya (Task 87).

Ek poem par Gemini ki 1 request. Gemini na chale to keyword wala local andaza.
Gaana (melodic) abhi tayyar nahi (Task 98), isliye effective delivery abhi hamesha "spoken" hai.
"""
import copy
from datetime import datetime

from pydantic import BaseModel

from app.services import shayari_core as core
from app.services import shayari_ledger as ledger
from app.services import shayari_text as text_mod

ANALYSIS_FILE = "shayari_analysis.json"
EMOTIONS = ("romantic", "heartbreak", "sad", "motivational", "spiritual", "nostalgic", "joyful",
            "philosophical", "patriotic", "neutral")
ALIASES = {
    "love": "romantic", "romance": "romantic", "longing": "nostalgic", "grief": "sad", "sorrow": "sad",
    "melancholy": "sad", "pain": "heartbreak", "betrayal": "heartbreak", "breakup": "heartbreak",
    "hope": "motivational", "inspiring": "motivational", "inspirational": "motivational",
    "courage": "motivational", "devotion": "spiritual", "religious": "spiritual", "sufi": "spiritual",
    "happy": "joyful", "happiness": "joyful", "celebration": "joyful", "reflective": "philosophical",
    "wisdom": "philosophical", "nation": "patriotic", "homeland": "patriotic", "nostalgia": "nostalgic",
    "calm": "neutral",
}
DELIVERY_MODES = ("spoken", "melodic")
MELODIC_READY = False  # Task 98 ke baad True hoga
# Sirf purane music.py (assets/music) ke mood ke liye. Task 89 ka music zyada tafseel use karega.
MUSIC_MOOD = {
    "romantic": "calm", "heartbreak": "dramatic", "sad": "calm", "motivational": "inspiring",
    "spiritual": "calm", "nostalgic": "calm", "joyful": "upbeat", "philosophical": "mysterious",
    "patriotic": "inspiring", "neutral": "calm",
}
SYSTEM = (
    "You are a careful poetry analyst for Urdu, Sindhi and English poems. Be honest about uncertainty. "
    "Never invent facts about the poet and never quote long passages."
)

KEYWORDS = {
    "romantic": ["love", "beloved", "kiss", "your eyes", "ishq", "mohabbat", "pyar",
                 "\u0639\u0634\u0642", "\u0645\u062d\u0628\u062a"],
    "heartbreak": ["betray", "heartbreak", "broken heart", "bewafa", "judai", "separation",
                   "\u062c\u062f\u0627\u0626\u06cc"],
    "sad": ["tears", "sorrow", "grief", "lonely", "dard", "gham", "aansu",
            "\u0622\u0646\u0633\u0648", "\u063a\u0645", "\u062f\u0631\u062f", "\u062a\u0646\u06c1\u0627\u0626\u06cc"],
    "motivational": ["rise", "courage", "never give up", "hope", "dream", "himmat", "hausla",
                     "\u062d\u0648\u0635\u0644\u06c1", "\u0627\u0645\u06cc\u062f"],
    "spiritual": ["god", "prayer", "divine", "soul", "allah", "dua", "\u062e\u062f\u0627", "\u062f\u0639\u0627"],
    "nostalgic": ["remember", "memories", "childhood", "yaad", "\u06cc\u0627\u062f"],
    "joyful": ["joy", "laugh", "happy", "khushi", "\u062e\u0648\u0634\u06cc"],
    "philosophical": ["life", "time", "truth", "world", "zindagi", "\u0632\u0646\u062f\u06af\u06cc"],
    "patriotic": ["homeland", "nation", "watan", "\u0648\u0637\u0646"],
}


class UnitDraft(BaseModel):
    index: int
    emotion: str
    intensity: int
    meaning: str
    imagery: list[str]


class AnalysisDraft(BaseModel):
    overall_emotion: str
    secondary_emotions: list[str]
    theme: str
    summary: str
    intensity: int
    melodic_suitable: bool
    cautions: list[str]
    units: list[UnitDraft]


def normalize_emotion(value) -> str:
    v = str(value or "").strip().lower()
    if v in EMOTIONS:
        return v
    return ALIASES.get(v, "neutral")


def _strict_emotion(value) -> str:
    v = str(value or "").strip().lower()
    if v not in EMOTIONS:
        raise ValueError("Emotion galat hai: %r. Maujood: %s" % (value, ", ".join(EMOTIONS)))
    return v


def _clamp_int(value, lo=1, hi=10, default=5) -> int:
    try:
        v = int(value)
    except (TypeError, ValueError):
        v = default
    return max(lo, min(hi, v))


def _clean_list(items, limit, max_len=60) -> list[str]:
    out: list[str] = []
    for item in items or []:
        s = " ".join(str(item).split())[:max_len]
        if s and s.lower() not in [o.lower() for o in out]:
            out.append(s)
        if len(out) >= limit:
            break
    return out


def build_prompt(poem) -> str:
    blocks = ["[%d]\n%s" % (u["index"], u["text"]) for u in poem["units"]]
    return (
        "Poetry language: %s\n"
        "Allowed emotions (use exactly these words): %s\n\n"
        "Analyse this poem. Fill these fields:\n"
        "- overall_emotion, secondary_emotions (up to 3), theme (short English phrase), "
        "summary (2 sentences, English), intensity (1-10)\n"
        "- melodic_suitable: true only if the poem has a clear rhythm or refrain that suits gentle singing\n"
        "- cautions: anything unclear, ambiguous or possibly offensive (empty list if none)\n"
        "- units: one entry per numbered unit below with index, emotion, intensity (1-10), "
        "meaning (1-2 English sentences) and imagery (2-4 concrete visual elements such as objects, places, "
        "light or weather; no real people, brands or copyrighted characters)\n"
        "Do not invent facts about the poet. If a word is unclear, say so in cautions.\n\n"
        "POEM UNITS:\n%s" % (poem["language"], ", ".join(EMOTIONS), "\n\n".join(blocks))
    )


def _delivery_fields(melodic_suitable):
    recommended = "melodic" if melodic_suitable else "spoken"
    note = ""
    if recommended == "melodic" and not MELODIC_READY:
        note = "Gaana (melodic) abhi tayyar nahi (Task 98), spoken recitation use hogi."
    return recommended, note


def finalize(draft, poem, now=datetime.now) -> dict:
    overall = normalize_emotion(draft.overall_emotion)
    secondary = []
    for e in draft.secondary_emotions or []:
        n = normalize_emotion(e)
        if n != overall and n not in secondary:
            secondary.append(n)
    by_index = {}
    for u in draft.units or []:
        by_index.setdefault(int(u.index), u)
    rows, missing = [], []
    for pu in poem["units"]:
        d = by_index.get(int(pu["index"]))
        if d is None:
            missing.append(pu["index"])
            rows.append({"index": pu["index"], "emotion": overall, "intensity": _clamp_int(draft.intensity),
                         "meaning": "", "imagery": [], "filled": True})
        else:
            rows.append({"index": pu["index"], "emotion": normalize_emotion(d.emotion),
                         "intensity": _clamp_int(d.intensity), "meaning": " ".join(str(d.meaning).split())[:300],
                         "imagery": _clean_list(d.imagery, 5), "filled": False})
    cautions = _clean_list(draft.cautions, 5, max_len=200)
    if missing:
        cautions.append("Gemini ne units %s ka tajziya nahi diya, overall emotion lagayi gayi." % missing)
    if poem["language"] == "Sindhi":
        cautions.append("Sindhi ka tajziya Urdu/English se kam bharosemand ho sakta hai, khud padh kar check karein.")
    recommended, note = _delivery_fields(draft.melodic_suitable)
    return {
        "version": 1, "language": poem["language"], "source": "gemini", "model": "",
        "overall_emotion": overall, "secondary_emotions": secondary[:3],
        "theme": " ".join(str(draft.theme).split())[:120], "summary": " ".join(str(draft.summary).split())[:500],
        "intensity": _clamp_int(draft.intensity), "music_mood": MUSIC_MOOD[overall],
        "delivery_recommended": recommended, "delivery": "spoken", "delivery_note": note,
        "cautions": cautions, "units": rows, "created_at": now().replace(microsecond=0).isoformat(),
    }


def _score(text) -> dict:
    low = (text or "").lower()
    return {e: sum(low.count(k) for k in kws) for e, kws in KEYWORDS.items()}


def fallback_analysis(poem, now=datetime.now) -> dict:
    """Gemini ke baghair keyword wala andaza. Kam bharosemand, is liye caution lagta hai."""
    totals = {e: 0 for e in KEYWORDS}
    rows = []
    for pu in poem["units"]:
        scores = _score(pu["text"])
        for e, n in scores.items():
            totals[e] += n
        best = max(scores, key=scores.get)
        hits = scores[best]
        rows.append({"index": pu["index"], "emotion": best if hits else "neutral",
                     "intensity": min(10, 4 + hits * 2) if hits else 4, "meaning": "", "imagery": [],
                     "filled": False})
    top = max(totals, key=totals.get)
    overall = top if totals[top] else "neutral"
    cautions = ["Keyword-based andaza hai, matlab aur imagery khali hain. Manual review karein."]
    if poem["language"] == "Sindhi":
        cautions.append("Sindhi ke liye keyword rules maujood nahi, emotion khud chunein.")
    return {
        "version": 1, "language": poem["language"], "source": "fallback", "model": "",
        "overall_emotion": overall, "secondary_emotions": [], "theme": "", "summary": "",
        "intensity": min(10, 4 + totals[top] * 2) if totals[top] else 4, "music_mood": MUSIC_MOOD[overall],
        "delivery_recommended": "spoken", "delivery": "spoken", "delivery_note": "",
        "cautions": cautions, "units": rows, "created_at": now().replace(microsecond=0).isoformat(),
    }


def analyze_poem(poem, client=None, *, run_dir=None, db_path=None, video_id=None,
                 use_fallback_on_error=True, now=datetime.now) -> dict:
    poem = text_mod.assert_ready(poem)  # rights ke baghair Gemini ko request nahi jati
    source, model = "gemini", ""
    try:
        if client is None:
            from app.services.gemini_client import make_gemini_client
            client = make_gemini_client()
        draft = client.generate_json(build_prompt(poem), AnalysisDraft, system=SYSTEM, temperature=0.3)
        analysis = finalize(draft, poem, now=now)
        model = str(getattr(client, "model", "") or "")
    except Exception as exc:  # noqa: BLE001
        if not use_fallback_on_error:
            raise core.ShayariError("Emotion tajziya fail: %s" % exc) from exc
        analysis = fallback_analysis(poem, now=now)
        analysis["cautions"].insert(
            0, "Gemini tajziya nahi ho saka (%s). Keyword-based andaza use hua, manual review karein."
            % str(exc)[:120])
        source = "fallback"
    analysis["source"] = source
    analysis["model"] = model
    if run_dir:
        core.write_json(_path(run_dir), analysis)
    if db_path:
        if source == "gemini":
            ledger.record_asset(db_path, "text", ANALYSIS_FILE, "Gemini API",
                                "AI-generated analysis (Google Gemini API terms apply)", video_id=video_id,
                                run_dir=run_dir, model=model, prompt=build_prompt(poem))
        else:
            ledger.record_asset(db_path, "text", ANALYSIS_FILE, "local keyword rules",
                                "own code (no third-party content)", video_id=video_id, run_dir=run_dir)
    return analysis


def apply_overrides(analysis, overrides) -> dict:
    """UI se manual badlav: overall_emotion, delivery, units {index: {emotion, intensity}}."""
    out = copy.deepcopy(analysis)
    ov = overrides or {}
    if ov.get("overall_emotion") is not None:
        out["overall_emotion"] = _strict_emotion(ov["overall_emotion"])
        out["music_mood"] = MUSIC_MOOD[out["overall_emotion"]]
    if ov.get("delivery") is not None:
        d = str(ov["delivery"]).strip().lower()
        if d not in DELIVERY_MODES:
            raise ValueError("Delivery galat hai. Maujood: " + ", ".join(DELIVERY_MODES))
        if d == "melodic" and not MELODIC_READY:
            raise ValueError("Melodic (gaana) abhi tayyar nahi (Task 98). Spoken use karein.")
        out["delivery"] = d
    for key, change in (ov.get("units") or {}).items():
        idx = int(key)
        row = next((u for u in out["units"] if int(u["index"]) == idx), None)
        if row is None:
            raise ValueError("Unit %s nahi mila" % key)
        if "emotion" in change:
            row["emotion"] = _strict_emotion(change["emotion"])
        if "intensity" in change:
            row["intensity"] = _clamp_int(change["intensity"])
    if not str(out.get("source") or "").endswith("+manual"):
        out["source"] = str(out.get("source") or "") + "+manual"
    return out


def unit_info(analysis, index) -> dict:
    a = analysis or {}
    for u in a.get("units") or []:
        if int(u.get("index", -1)) == int(index):
            return u
    return {"index": index, "emotion": a.get("overall_emotion") or "neutral", "intensity": a.get("intensity") or 5}


def _path(run_dir):
    from pathlib import Path
    return Path(run_dir) / ANALYSIS_FILE


def save_analysis(run_dir, analysis):
    return core.write_json(_path(run_dir), analysis)


def load_analysis(run_dir):
    return core.read_json(_path(run_dir))
