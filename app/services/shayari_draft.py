"""Task 109: AI draft, qafiya/radeef madad aur pronunciation preview.

AI draft hamesha "ai_generated" likha jata hai aur original declare nahi hota.
Rights ka faisla aur declaration Naya Video mein aap khud karte hain.
"""
from __future__ import annotations

import re
import time
from collections import Counter
from pathlib import Path

from pydantic import BaseModel

from app.services import shayari_core as core
from app.services import shayari_pronounce as pron

DRAFT_LANGUAGES = ("Urdu", "English")
MAX_TOPIC = 200
MAX_COUPLETS = 8
MAX_LINE_CHARS = 200
MAX_PREVIEW_CHARS = 300
VOICES = {"Urdu": "ur-PK-UzmaNeural", "English": "en-US-AriaNeural"}
DRAFTS_DIR = "output/shayari_drafts"
RHYME_MODES = ("ghazal", "all")
NOTICE = ("Ye AI draft hai, original ya aap ki likhi shayari nahi. Publish se pehle khud padhein; "
          "kisi maujooda shayari se milta ho to badal dein. Rights ka declaration Naya Video mein aap khud karte hain.")
SYSTEM = ("You are a careful poet writing original verse. Never copy or closely imitate existing poems, "
          "song lyrics or named poets, and never quote them.")

_MARKS = re.compile("[\u064b-\u065f\u0670]")


class DraftError(RuntimeError):
    pass


class DraftOut(BaseModel):
    title: str
    lines: list[str]


def _norm(text, limit=None) -> str:
    s = " ".join(str(text or "").split())
    return s[:limit] if limit else s


def _words(line) -> list[str]:
    s = str(line or "")
    for ch in ("\u200c", "\u200d", "\u200e", "\u200f"):
        s = s.replace(ch, "")
    s = _MARKS.sub("", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return s.lower().split()


def analyze_rhyme(text, mode="ghazal") -> dict:
    """Local qafiya/radeef andaza. Spelling ke aakhri harf dekhta hai, awaaz nahi."""
    if mode not in RHYME_MODES:
        raise DraftError("mode in mein se ho: " + ", ".join(RHYME_MODES))
    rows = []
    for no, raw in enumerate([ln for ln in str(text or "").splitlines() if ln.strip()], 1):
        w = _words(raw)
        if w:
            rows.append((no, w))
    checked = [r for i, r in enumerate(rows) if mode == "all" or i == 0 or i % 2 == 1]
    n = len(checked)
    out = {"mode": mode, "lines_checked": n, "radeef": None, "qafiya_ending": None,
           "issues": [], "balance": [], "ok": False, "summary": ""}
    if n < 2:
        out["summary"] = "Kam az kam 2 lines chahiye (ghazal mode mein pehli aur doosri line)."
        return out
    need = max(2, (n + 1) // 2)

    radeef_k, radeef_t = 0, ()
    c1 = Counter(tuple(w[-1:]) for _, w in checked if len(w) > 1)
    if c1:
        tail1, cnt1 = c1.most_common(1)[0]
        if cnt1 >= need:
            radeef_k, radeef_t = 1, tail1
            for k in (3, 2):  # lambi radeef tabhi jab utni hi lines cover kare
                c = Counter(tuple(w[-k:]) for _, w in checked if len(w) > k)
                if c:
                    tail, cnt = c.most_common(1)[0]
                    if cnt == cnt1 and tail[-1:] == tail1:
                        radeef_k, radeef_t = k, tail
                        break
    out["radeef"] = " ".join(radeef_t) if radeef_k else None

    qwords = []
    for no, w in checked:
        has = radeef_k == 0 or (len(w) > radeef_k and tuple(w[-radeef_k:]) == radeef_t)
        if has:
            qwords.append((no, w[-radeef_k - 1]))
        else:
            out["issues"].append({"line": no, "message": "Radeef '%s' nahi mili" % out["radeef"]})

    c2 = Counter(x[-2:] for _, x in qwords if len(x) >= 2)
    if c2:
        end2, cnt2 = c2.most_common(1)[0]
        if cnt2 >= need:
            out["qafiya_ending"] = end2
            for length in (5, 4, 3):  # lamba ending tabhi jab utni hi lines cover kare
                c = Counter(x[-length:] for _, x in qwords if len(x) >= length)
                if c:
                    ending, cnt = c.most_common(1)[0]
                    if cnt == cnt2 and ending.endswith(end2):
                        out["qafiya_ending"] = ending
                        break
    if out["qafiya_ending"]:
        for no, x in qwords:
            if not x.endswith(out["qafiya_ending"]):
                out["issues"].append({"line": no, "message": "Qafiya '%s' nahi milta: '%s'" % (out["qafiya_ending"], x)})

    counts = sorted(len(w) for _, w in checked)
    median = counts[len(counts) // 2]
    for no, w in checked:
        if abs(len(w) - median) > 3:
            out["balance"].append({"line": no, "message": "Line ke lafz baqi lines se kaafi alag hain"})

    out["issues"].sort(key=lambda i: i["line"])
    found = out["radeef"] or out["qafiya_ending"]
    out["ok"] = bool(found) and not out["issues"]
    if not found:
        out["summary"] = "Koi saaf radeef ya qafiya nahi mila."
    else:
        out["summary"] = "Radeef: %s | Qafiya ending: %s | masle: %d" % (
            out["radeef"] or "-", out["qafiya_ending"] or "-", len(out["issues"]))
    return out


def script_warning(language, text):
    """Draft ki script zaban se na mile to warning (Roman Urdu ya ulta)."""
    arabic = sum(1 for ch in str(text or "") if "\u0600" <= ch <= "\u06ff")
    latin = sum(1 for ch in str(text or "") if ch.isascii() and ch.isalpha())
    total = arabic + latin
    if not total:
        return None
    if language == "Urdu" and latin / total > 0.5:
        return "Draft Roman Urdu (Latin harf) mein aaya hai; Urdu script chahiye to dobara banayein ya khud likhein"
    if language == "English" and arabic / total > 0.5:
        return "Draft English ke bajaye Arabic script mein aaya hai"
    return None


def build_prompt(topic, language, couplets, emotion="", radeef="", qafiya="") -> str:
    script = ("Urdu, written ONLY in Urdu/Arabic script letters (never Roman or Latin transliteration)"
              if language == "Urdu" else "English")
    parts = [
        "Write an ORIGINAL %s poem of exactly %d couplets (%d lines, one line per misra) about: %s."
        % (script, couplets, couplets * 2, topic),
        "Do not quote, copy or closely imitate any existing poem, song lyric or poet. Do not name any real poet.",
        "Keep every line short (under 12 words) and natural to recite aloud.",
    ]
    if emotion:
        parts.append("Mood: %s." % emotion)
    if radeef:
        parts.append("Use the refrain (radeef) '%s' at the end of the second line of every couplet "
                     "and at the end of the first line of the first couplet." % radeef)
    if qafiya:
        parts.append("Rhyme (qafiya) hint: the rhyming word before the refrain should end with the sound '%s'." % qafiya)
    if radeef or qafiya:
        parts.append("Keep the same rhyme in the second line of every couplet.")
    parts.append("Return JSON with 'title' (short) and 'lines' (list of strings, no numbering, no blank lines).")
    return "\n".join(parts)


def generate_draft(topic, language="Urdu", couplets=4, emotion="", radeef="", qafiya="", client=None) -> dict:
    core.require_enabled()
    topic = _norm(topic)
    if not topic:
        raise DraftError("Topic likhna zaroori hai")
    if len(topic) > MAX_TOPIC:
        raise DraftError("Topic %d harf se chhota rakhein" % MAX_TOPIC)
    if language not in DRAFT_LANGUAGES:
        raise DraftError("Zaban in mein se ho: " + ", ".join(DRAFT_LANGUAGES))
    if isinstance(couplets, bool) or not isinstance(couplets, int) or not (1 <= couplets <= MAX_COUPLETS):
        raise DraftError("Sher 1 se %d tak hon" % MAX_COUPLETS)
    emotion, radeef, qafiya = _norm(emotion, 60), _norm(radeef, 60), _norm(qafiya, 60)
    if client is None:
        from app.services.gemini_client import make_gemini_client
        client = make_gemini_client()
    out = client.generate_json(build_prompt(topic, language, couplets, emotion, radeef, qafiya),
                               DraftOut, system=SYSTEM, temperature=0.9)
    lines = [_norm(x, MAX_LINE_CHARS) for x in out.lines]
    lines = [x for x in lines if x]
    if len(lines) < 2:
        raise DraftError("AI ne kafi lines nahi di, dobara koshish karein")
    warnings = []
    if len(lines) > couplets * 2:
        lines = lines[:couplets * 2]
        warnings.append("AI ne zyada lines di thin, %d tak kaat di gayin" % (couplets * 2))
    if len(lines) % 2:
        warnings.append("Lines ki ginti taaq hai: aakhri sher adhura ho sakta hai")
    text = "\n".join(lines)
    rhyme = analyze_rhyme(text, "ghazal")
    if radeef:
        want = " ".join(_words(radeef))
        got = rhyme["radeef"] or ""
        if want and not (got == want or got.endswith(" " + want)):
            warnings.append("Maangi hui radeef '%s' draft mein nahi mili" % radeef)
    mismatch = script_warning(language, text)
    if mismatch:
        warnings.append(mismatch)
    return {"origin": "ai_generated", "original_declared": False, "topic": topic, "language": language,
            "emotion": emotion, "title": _norm(out.title, 100) or topic, "lines": lines, "text": text,
            "rhyme": rhyme, "warnings": warnings, "notice": NOTICE,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def save_draft(draft, base_dir=DRAFTS_DIR) -> Path:
    base = Path(base_dir)
    base.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    n = 0
    while (base / ("%s_%02d.json" % (stamp, n))).exists():
        n += 1
    return core.write_json(base / ("%s_%02d.json" % (stamp, n)), draft)


def list_drafts(base_dir=DRAFTS_DIR) -> list[dict]:
    base = Path(base_dir)
    if not base.is_dir():
        return []
    out = []
    for f in sorted(base.glob("*.json"), reverse=True):
        d = core.read_json(f)
        if isinstance(d, dict):
            out.append({"path": str(f), "title": d.get("title", ""), "language": d.get("language", ""),
                        "generated_at": d.get("generated_at", "")})
    return out


def pronounce_preview(text, language, rules=None) -> dict:
    text = _norm(text)
    if not text:
        raise DraftError("Text likhna zaroori hai")
    spoken = pron.apply(text, language, rules)
    return {"original": text, "spoken_text": spoken, "changed": spoken != text}


def _edge_save(text, voice, out_path) -> None:
    import asyncio

    import edge_tts

    async def go():
        await edge_tts.Communicate(text, voice).save(str(out_path))

    asyncio.run(go())


def synthesize_preview(text, language, out_path, synth=None) -> Path:
    """Chhota audio sunne ke liye. Edge TTS ka license UNVERIFIED hai: publish ke liye nahi."""
    text = _norm(text)
    if not text:
        raise DraftError("Text likhna zaroori hai")
    if len(text) > MAX_PREVIEW_CHARS:
        raise DraftError("Preview %d harf tak" % MAX_PREVIEW_CHARS)
    if language not in VOICES:
        raise DraftError("Zaban in mein se ho: " + ", ".join(VOICES))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    (synth or _edge_save)(text, VOICES[language], str(out))
    if not out.exists() or out.stat().st_size == 0:
        raise DraftError("Audio nahi bani")
    return out