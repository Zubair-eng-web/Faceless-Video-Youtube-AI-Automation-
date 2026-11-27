"""Poetry input (Task 86): zaban pehchan, text safai, sher/misra taqseem aur rights declaration."""
import re
from datetime import datetime
from pathlib import Path

from app.services import shayari_core as core

MAX_CHARS = 4000
MAX_UNITS = 60
WORDS_PER_SECOND = 1.6
PAUSE_PER_UNIT = 1.0
UNIT_MODES = ("auto", "couplet", "stanza", "line")
RIGHTS_TYPES = ("original", "public_domain", "licensed", "permission")

# Sindhi ke khaas huroof (Urdu mein nahi hote) aur Urdu ke khaas huroof
SINDHI_ONLY = set("\u067a\u067b\u067d\u067f\u0680\u0683\u0684\u0687\u068a\u068c\u068d\u068f"
                  "\u0699\u06aa\u06b1\u06b3\u06bb\u06a6")
URDU_ONLY = set("\u0679\u0688\u0691\u06ba\u06d2\u06c1\u06c3\u06cc")

ROMAN_URDU_WORDS = frozenset("""
dil ishq mohabbat muhabbat mohabat yaar yaad zindagi rooh dard gham khwab khuwab raat chand
intezar intezaar wafa bewafa judai sanam jaan aankhen ankhein nahi nahin tera teri mera meri
mere tere hai hain tha thi hota hoti kya kyun kyon aur bhi woh wo ye yeh jab tab kabhi sab koi
hoon hun raha rahi rahe gaya gayi gaye kar ab ka ki ke ko se na mein tum aap bina mausam
""".split())

_INVISIBLE = dict.fromkeys(map(ord, "\ufeff\u200b\u2060\u00ad"), None)
# Sirf Urdu text par: Arabic kaf/yeh/heh ko Urdu wale huroof se badalna
URDU_FIXES = {0x0643: "\u06a9", 0x064a: "\u06cc", 0x0649: "\u06cc", 0x0647: "\u06c1"}


def _script_counts(text):
    arabic = latin = deva = 0
    for ch in text:
        o = ord(ch)
        if 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF:
            if ch.isalpha():
                arabic += 1
        elif 0x0900 <= o <= 0x097F:
            deva += 1
        elif o < 128 and ch.isalpha():
            latin += 1
    return arabic, latin, deva


def _result(language, script, confidence, reason):
    return {"language": language, "script": script, "confidence": round(confidence, 2), "reason": reason,
            "supported": language in core.SUPPORTED_LANGUAGES, "voice_ready": language in core.VOICE_READY}


def detect_language(text) -> dict:
    """Andaza (heuristic). Galat lage to UI se zaban khud chunein."""
    arabic, latin, deva = _script_counts(text or "")
    if arabic + latin + deva == 0:
        raise ValueError("Text mein koi harf nahi mila")
    if deva > arabic + latin:
        return _result("Hindi", "devanagari", 0.9, "Devanagari (Hindi) text mila")
    share = arabic / (arabic + latin)
    script = "arabic" if share >= 0.9 else ("latin" if share <= 0.1 else "mixed")
    if share >= 0.5:
        s_hits = sum(1 for ch in text if ch in SINDHI_ONLY)
        u_hits = sum(1 for ch in text if ch in URDU_ONLY)
        ratio = s_hits / arabic
        if s_hits >= 2 and ratio >= 0.03:
            return _result("Sindhi", script, min(0.95, 0.6 + ratio * 3),
                           "%d Sindhi-khaas huroof mile" % s_hits)
        return _result("Urdu", script, 0.9 if u_hits else 0.6,
                       "Arabic script, Sindhi-khaas huroof nahi" + ("" if u_hits else " (Urdu nishaniyan bhi kam)"))
    tokens = re.findall(r"[a-z']+", text.lower())
    hits = sum(1 for t in tokens if t in ROMAN_URDU_WORDS)
    if len(tokens) >= 3 and hits >= 2 and hits / len(tokens) >= 0.25:
        return _result("Roman Urdu", script, min(0.95, 0.5 + hits / len(tokens)),
                       "%d Roman Urdu alfaz mile" % hits)
    return _result("English", script, 0.9 if hits == 0 else 0.6, "Latin script, Roman Urdu alfaz kam")


def normalize_text(text, language=None) -> str:
    """Halki safai: line endings, chhupe huroof, faltu space. Shayari ke alfaz nahi badalta."""
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\u2028", "\n").replace("\u2029", "\n")
    t = t.translate(_INVISIBLE)  # ZWNJ (\u200c) Urdu ke liye zaroori hai, wo rehta hai
    if language == "Urdu":
        t = t.translate(URDU_FIXES)
    lines = [re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in t.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _stanzas(text):
    out, cur = [], []
    for ln in text.split("\n"):
        s = ln.strip()
        if s:
            cur.append(s)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _chunks(lines, n):
    return [lines[i:i + n] for i in range(0, len(lines), n)]


def split_units(text, unit="auto", lines_per_unit=2) -> list[dict]:
    """Misron ko units (sher/bund) mein baantna. Har unit ek scene aur ek recitation hissa banega."""
    if unit not in UNIT_MODES:
        raise ValueError("unit galat hai. Maujood: " + ", ".join(UNIT_MODES))
    n = max(1, int(lines_per_unit))
    stanzas = _stanzas(text)
    if unit == "line":
        groups = [[ln] for st in stanzas for ln in st]
    elif unit == "couplet":
        groups = [c for st in stanzas for c in _chunks(st, n)]
    elif unit == "stanza":
        groups = stanzas
    else:
        groups = []
        for st in stanzas:
            if len(stanzas) == 1 or len(st) > 4:
                groups.extend(_chunks(st, n))
            else:
                groups.append(st)
    units = []
    for i, lines in enumerate(groups, 1):
        joined = "\n".join(lines)
        units.append({"index": i, "lines": lines, "text": joined, "word_count": len(joined.split())})
    return units


def estimate_seconds(units) -> float:
    words = sum(u["word_count"] for u in units)
    return round(words / WORDS_PER_SECOND + len(units) * PAUSE_PER_UNIT, 1)


def validate_rights(decl, today_year=None) -> dict:
    """Rights declaration ki jaanch. Ye qanooni mashwara nahi, sirf ek yaad-dehani checklist hai."""
    year = int(today_year or datetime.now().year)
    blocking, warnings = [], []
    if not isinstance(decl, dict) or not decl:
        return {"ok": False, "blocking": ["rights declaration nahi di gayi"], "warnings": []}
    kind = str(decl.get("type") or "").strip().lower()
    poet = str(decl.get("poet") or "").strip()
    if kind not in RIGHTS_TYPES:
        blocking.append("rights type chunein: " + ", ".join(RIGHTS_TYPES))
    elif kind == "original":
        if not decl.get("confirmed_original"):
            blocking.append("original shayari ki tasdeeq zaroori hai (confirmed_original)")
    else:
        if not poet:
            blocking.append("shayar ka naam zaroori hai")
        if kind == "public_domain":
            if not str(decl.get("source") or "").strip():
                blocking.append("public domain ke liye source/edition likhein")
            try:
                death = int(decl.get("death_year"))
            except (TypeError, ValueError):
                death = None
            if death is None:
                blocking.append("shayar ke inteqal ka saal (death_year) zaroori hai")
            elif death + 50 >= year:
                blocking.append("shayar ke inteqal ko 50 saal nahi hue, copyright baqi ho sakta hai")
            elif death + 70 >= year:
                warnings.append("kuch mulkon (life+70) mein copyright abhi baqi ho sakta hai, "
                                "apni audience ke mulk ka rule check karein")
        else:
            if len(str(decl.get("license_note") or "").strip()) < 5:
                blocking.append("license ya ijazat ka hawala (license_note) likhein")
        if decl.get("is_translation") and not str(decl.get("translator") or "").strip():
            warnings.append("translation/edition ka apna copyright hota hai, translator ka naam aur license likhein")
    return {"ok": not blocking, "blocking": blocking, "warnings": warnings}


def build_poem(text, language=None, rights=None, title="", unit="auto", now=datetime.now) -> dict:
    raw = text or ""
    if not raw.strip():
        raise ValueError("Shayari ka text khali hai")
    if len(raw) > MAX_CHARS:
        raise ValueError("Text bohat lamba hai (%d harf). Hadd %d harf." % (len(raw), MAX_CHARS))
    detection = detect_language(raw)
    if detection["script"] == "devanagari":
        raise ValueError("Devanagari (Hindi) text abhi supported nahi. Urdu, Sindhi ya English use karein.")
    names = {n.lower(): n for n in core.SUPPORTED_LANGUAGES}
    wanted = (language or "").strip()
    if wanted:
        if wanted.lower() not in names:
            raise ValueError("Zaban supported nahi: %s. Maujood: %s" % (wanted, ", ".join(core.SUPPORTED_LANGUAGES)))
        chosen = names[wanted.lower()]
    else:
        chosen = detection["language"]
    warnings = []
    if chosen != detection["language"]:
        warnings.append("Aap ne %s chuna, lekin text %s lagta hai (pehchan: %s). Dobara check karein."
                        % (chosen, detection["language"], detection["reason"]))
    clean = normalize_text(raw, chosen)
    units = split_units(clean, unit)
    if not units:
        raise ValueError("Text mein koi misra nahi mila")
    if len(units) > MAX_UNITS:
        raise ValueError("Bohat zyada units (%d). Hadd %d." % (len(units), MAX_UNITS))
    if chosen == "Sindhi":
        from app.services import shayari_sindhi_letters as sl
        warnings.extend(sl.check_warnings(clean))
    est = estimate_seconds(units)
    if est > core.SHORT_MAX_SECONDS:
        warnings.append("Andaza %.0f second hai, Short ki hadd %d second hai. Shayari chhoti karein."
                        % (est, core.SHORT_MAX_SECONDS))
    if chosen not in core.VOICE_READY:
        warnings.append("%s ki awaaz abhi khud nahi banti (Sindhi: Task 97, Roman Urdu: Urdu script chahiye). "
                        "Apni recording upload karein ya text Urdu script mein dein." % chosen)
    stamp = now().replace(microsecond=0).isoformat()
    decl = dict(rights) if isinstance(rights, dict) else {}
    if decl:
        decl.setdefault("declared_at", stamp)
    return {
        "version": 1,
        "title": (title or "").strip(),
        "language": chosen,
        "detected": detection,
        "unit_mode": unit,
        "text": clean,
        "units": units,
        "stats": {"lines": sum(len(u["lines"]) for u in units), "units": len(units),
                  "words": sum(u["word_count"] for u in units), "chars": len(clean), "est_seconds": est},
        "rights": decl,
        "rights_check": validate_rights(decl),
        "warnings": warnings,
        "created_at": stamp,
    }


def assert_ready(poem) -> dict:
    """Aage ke kisi bhi step (awaaz, music, video) se pehle: rights adhoori hon to error."""
    if not isinstance(poem, dict) or not poem.get("units"):
        raise core.ShayariError("Shayari ka text ya units nahi hain")
    if poem.get("language") not in core.SUPPORTED_LANGUAGES:
        raise core.ShayariError("Shayari ki zaban supported nahi")
    check = validate_rights(poem.get("rights"))
    if not check["ok"]:
        raise core.ShayariError("Rights declaration adhoori hai: " + "; ".join(check["blocking"]))
    return poem


def save_poem(run_dir, poem) -> Path:
    return core.write_json(Path(run_dir) / core.POEM_FILE, poem)


def load_poem(run_dir):
    return core.read_json(Path(run_dir) / core.POEM_FILE)
