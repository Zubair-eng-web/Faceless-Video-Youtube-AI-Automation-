"""Character aur Voice library (Task 106).

Kirdar (character), narrator aur host ke profiles: har ek ki Edge TTS awaaz, raftaar (rate), pitch,
pronunciation dictionary aur apni upload ki hui assets (image/audio).
Voice cloning NAHI hai: awaaz sirf Edge TTS ki maujooda awaazon mein se chuni jati hai.
Kisi asli shakhs ya mashhoor awaaz ki nakal nahi. Tables CREATE IF NOT EXISTS se khud banti hain.
"""
import hashlib
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from app.core import db as core_db
from app.core.config import BASE_DIR
from app.services import tts

KINDS = ("character", "narrator", "host")
ASSET_KINDS = ("image", "audio", "other")
ASSET_EXT = {
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "audio": {".mp3", ".wav", ".m4a", ".ogg", ".flac"},
    "other": {".txt", ".json", ".pdf"},
}
MAX_ASSET_BYTES = 50 * 1024 * 1024
LIBRARY_DIR = Path(BASE_DIR) / "assets" / "library"
RATE_RANGE = (-35, 15)
PITCH_RANGE = (-12, 12)
LANG_PREFIX = {"English": "en", "Hindi": "hi", "Urdu": "ur", "Spanish": "es", "French": "fr", "Arabic": "ar"}
VOICE_RE = re.compile(r"^[a-z]{2,3}-[A-Z]{2}(-[A-Za-z]+)?-[A-Za-z0-9]+Neural$")
SUGGESTED = {
    "English": ["en-US-AriaNeural", "en-US-GuyNeural", "en-US-JennyNeural", "en-GB-RyanNeural", "en-GB-SoniaNeural"],
    "Urdu": ["ur-PK-UzmaNeural", "ur-IN-SalmanNeural", "ur-IN-GulNeural"],
    "Hindi": ["hi-IN-SwaraNeural"],
    "Spanish": ["es-ES-ElviraNeural", "es-MX-JorgeNeural"],
    "French": ["fr-FR-DeniseNeural"],
    "Arabic": ["ar-SA-ZariyahNeural", "ar-EG-SalmaNeural"],
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS lib_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    name TEXT NOT NULL COLLATE NOCASE,
    language TEXT NOT NULL,
    voice TEXT NOT NULL,
    rate_pct INTEGER NOT NULL DEFAULT 0,
    pitch_hz INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(kind, name)
);
CREATE TABLE IF NOT EXISTS lib_pronunciations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    language TEXT NOT NULL,
    word TEXT NOT NULL COLLATE NOCASE,
    spelling TEXT NOT NULL,
    profile_id INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(language, word, profile_id)
);
CREATE TABLE IF NOT EXISTS lib_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL DEFAULT 0,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL DEFAULT '',
    license TEXT NOT NULL,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


class LibraryError(ValueError):
    pass


class LibraryNotFound(LibraryError):
    pass


class LibraryDuplicate(LibraryError):
    pass


def _now():
    return datetime.now().isoformat(timespec="seconds")


def init_tables(db_path) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with core_db.connect(db_path) as con:
        con.executescript(SCHEMA)


def _text(value, label, limit, required=True):
    out = " ".join(str(value or "").split())
    if required and not out:
        raise LibraryError("%s khali hai" % label)
    if len(out) > limit:
        raise LibraryError("%s %d harf se lamba nahi ho sakta" % (label, limit))
    return out


def _int_in(value, lo, hi, label):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise LibraryError("%s number hona chahiye" % label)
    if not lo <= number <= hi:
        raise LibraryError("%s %d se %d ke beech hona chahiye" % (label, lo, hi))
    return number


def _kind(kind):
    k = str(kind or "").strip().lower()
    if k not in KINDS:
        raise LibraryError("Qism in mein se ho: " + ", ".join(KINDS))
    return k


def _language(language):
    name = str(language or "").strip().title()
    if name not in LANG_PREFIX:
        raise LibraryError("Zaban supported nahi. Maujood: " + ", ".join(LANG_PREFIX))
    return name


def _voice(language, voice):
    if not voice:
        return tts.pick_voice(language)
    v = str(voice).strip()
    if not VOICE_RE.match(v):
        raise LibraryError("Voice ka naam Edge TTS jaisa ho, jaise en-US-AndrewNeural. "
                           "Voice cloning aur file/URL support nahi.")
    if not v.startswith(LANG_PREFIX[language] + "-"):
        raise LibraryError("Voice %s is zaban (%s) se match nahi karti" % (v, language))
    return v


def _profile(row):
    d = dict(row)
    d["rate"] = "%+d%%" % d["rate_pct"]
    d["pitch"] = "%+dHz" % d["pitch_hz"]
    return d


def available_voices(language) -> list:
    """Suggested awaazen (Edge TTS). Koi aur valid naam bhi chal sakta hai, par online verify nahi hota."""
    lang = _language(language)
    prefix = LANG_PREFIX[lang] + "-"
    seen, out = set(), []
    pool = [tts.VOICES[lang]] + SUGGESTED.get(lang, []) + [v for v in tts.FALLBACK_VOICES.values() if v.startswith(prefix)]
    for v in pool:
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


# ---------- Profiles ----------
def create_profile(db_path, kind, name, language="English", voice=None, rate_pct=0, pitch_hz=0, description=""):
    kind = _kind(kind)
    name = _text(name, "Naam", 60)
    lang = _language(language)
    voice = _voice(lang, voice)
    rate = _int_in(rate_pct, RATE_RANGE[0], RATE_RANGE[1], "Rate")
    pitch = _int_in(pitch_hz, PITCH_RANGE[0], PITCH_RANGE[1], "Pitch")
    desc = _text(description, "Tafseel", 500, required=False)
    now = _now()
    try:
        with core_db.connect(db_path) as con:
            cur = con.execute(
                "INSERT INTO lib_profiles (kind, name, language, voice, rate_pct, pitch_hz, description, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (kind, name, lang, voice, rate, pitch, desc, now, now))
            row = con.execute("SELECT * FROM lib_profiles WHERE id = ?", (cur.lastrowid,)).fetchone()
    except sqlite3.IntegrityError as exc:
        raise LibraryDuplicate("'%s' naam ka %s profile pehle se maujood hai" % (name, kind)) from exc
    return _profile(row)


def get_profile(db_path, profile_id) -> dict:
    with core_db.connect(db_path) as con:
        row = con.execute("SELECT * FROM lib_profiles WHERE id = ?", (int(profile_id),)).fetchone()
    if row is None:
        raise LibraryNotFound("Profile nahi mila")
    return _profile(row)


def list_profiles(db_path, kind=None, language=None) -> list:
    where, params = [], []
    if kind:
        where.append("kind = ?")
        params.append(_kind(kind))
    if language:
        where.append("language = ?")
        params.append(_language(language))
    sql = "SELECT * FROM lib_profiles"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id"
    with core_db.connect(db_path) as con:
        return [_profile(r) for r in con.execute(sql, params).fetchall()]


_EDITABLE = ("name", "language", "voice", "rate_pct", "pitch_hz", "description")


def update_profile(db_path, profile_id, **fields) -> dict:
    cur = get_profile(db_path, profile_id)
    unknown = set(fields) - set(_EDITABLE)
    if unknown:
        raise LibraryError("Ye cheez badli nahi ja sakti: " + ", ".join(sorted(unknown)))
    merged = {k: cur[k] for k in _EDITABLE}
    merged.update({k: v for k, v in fields.items() if v is not None})
    lang = _language(merged["language"])
    if lang != cur["language"] and fields.get("voice") is None:
        merged["voice"] = None  # nayi zaban ki default awaaz
    name = _text(merged["name"], "Naam", 60)
    voice = _voice(lang, merged["voice"])
    rate = _int_in(merged["rate_pct"], RATE_RANGE[0], RATE_RANGE[1], "Rate")
    pitch = _int_in(merged["pitch_hz"], PITCH_RANGE[0], PITCH_RANGE[1], "Pitch")
    desc = _text(merged["description"], "Tafseel", 500, required=False)
    try:
        with core_db.connect(db_path) as con:
            con.execute(
                "UPDATE lib_profiles SET name = ?, language = ?, voice = ?, rate_pct = ?, pitch_hz = ?, "
                "description = ?, updated_at = ? WHERE id = ?",
                (name, lang, voice, rate, pitch, desc, _now(), cur["id"]))
    except sqlite3.IntegrityError as exc:
        raise LibraryDuplicate("'%s' naam ka profile pehle se maujood hai" % name) from exc
    return get_profile(db_path, cur["id"])


def delete_profile(db_path, profile_id) -> bool:
    prof = get_profile(db_path, profile_id)
    with core_db.connect(db_path) as con:
        con.execute("DELETE FROM lib_pronunciations WHERE profile_id = ?", (prof["id"],))
        con.execute("UPDATE lib_assets SET profile_id = 0 WHERE profile_id = ?", (prof["id"],))
        con.execute("DELETE FROM lib_profiles WHERE id = ?", (prof["id"],))
    return True


# ---------- Pronunciation ----------
def add_pronunciation(db_path, language, word, spelling, profile_id=0) -> dict:
    lang = _language(language)
    word = _text(word, "Lafz", 80)
    spelling = _text(spelling, "Spelling", 120)
    pid = int(profile_id or 0)
    if pid:
        prof = get_profile(db_path, pid)
        if prof["language"] != lang:
            raise LibraryError("Profile ki zaban (%s) aur rule ki zaban (%s) alag hain" % (prof["language"], lang))
    with core_db.connect(db_path) as con:
        con.execute(
            "INSERT INTO lib_pronunciations (language, word, spelling, profile_id, created_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(language, word, profile_id) DO UPDATE SET spelling = excluded.spelling",
            (lang, word, spelling, pid, _now()))
        row = con.execute("SELECT * FROM lib_pronunciations WHERE language = ? AND word = ? AND profile_id = ?",
                          (lang, word, pid)).fetchone()
    return dict(row)


def list_pronunciations(db_path, language=None, profile_id=None) -> list:
    where, params = [], []
    if language:
        where.append("language = ?")
        params.append(_language(language))
    if profile_id is not None:
        where.append("profile_id = ?")
        params.append(int(profile_id))
    sql = "SELECT * FROM lib_pronunciations"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id"
    with core_db.connect(db_path) as con:
        return [dict(r) for r in con.execute(sql, params).fetchall()]


def delete_pronunciation(db_path, rule_id) -> bool:
    with core_db.connect(db_path) as con:
        n = con.execute("DELETE FROM lib_pronunciations WHERE id = ?", (int(rule_id),)).rowcount
    if not n:
        raise LibraryNotFound("Rule nahi mila")
    return True


def rules_for(db_path, language, profile_id=0) -> dict:
    """Global rules, uske upar profile ke rules (profile wale jeet jate hain). Keys lowercase."""
    lang = _language(language)
    with core_db.connect(db_path) as con:
        rows = con.execute(
            "SELECT word, spelling FROM lib_pronunciations WHERE language = ? AND profile_id IN (0, ?) "
            "ORDER BY profile_id, id", (lang, int(profile_id or 0))).fetchall()
    return {r["word"].lower(): r["spelling"] for r in rows}


def apply_rules(text, rules) -> str:
    """Ek hi pass mein lafz badalta hai (ek rule ka output doosre rule se dobara nahi badalta)."""
    text = str(text or "")
    if not rules:
        return text
    words = sorted(rules, key=len, reverse=True)
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in words) + r")(?!\w)", re.IGNORECASE)
    return pattern.sub(lambda m: rules.get(m.group(0).lower(), m.group(0)), text)


def apply_pronunciation(db_path, text, language, profile_id=0) -> str:
    return apply_rules(text, rules_for(db_path, language, profile_id))


def resolve_profile(db_path, profile_id, text=None) -> dict:
    """Pipelines ke liye: profile ki voice/rate/pitch aur (agar text diya ho) pronunciation laga hua text."""
    prof = get_profile(db_path, profile_id)
    out = {"profile_id": prof["id"], "kind": prof["kind"], "name": prof["name"], "language": prof["language"],
           "voice": prof["voice"], "rate": prof["rate"], "pitch": prof["pitch"]}
    if text is not None:
        out["text"] = apply_pronunciation(db_path, text, prof["language"], prof["id"])
    return out


# ---------- Assets ----------
def _asset_kind(kind):
    k = str(kind or "").strip().lower()
    if k not in ASSET_KINDS:
        raise LibraryError("Asset ki qism in mein se ho: " + ", ".join(ASSET_KINDS))
    return k


def _safe_stem(filename):
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(str(filename)).stem).strip("_")
    return stem[:40] or "asset"


def add_asset_bytes(db_path, filename, data, kind, license_text, owner_confirmed=False, name=None,
                    profile_id=0, source="", library_dir=None) -> dict:
    if not owner_confirmed:
        raise LibraryError("Asset apni honi chahiye ya likhi ijazat maujood ho. owner_confirmed=True se tasdeeq dein.")
    lic = _text(license_text, "License", 200)
    kind = _asset_kind(kind)
    ext = Path(str(filename)).suffix.lower()
    if ext not in ASSET_EXT[kind]:
        raise LibraryError("%s ke liye ye format supported nahi. Maujood: %s" % (kind, ", ".join(sorted(ASSET_EXT[kind]))))
    if not data:
        raise LibraryError("File khali hai")
    if len(data) > MAX_ASSET_BYTES:
        raise LibraryError("File bohat barhi hai (hadd %d MB)" % (MAX_ASSET_BYTES // (1024 * 1024)))
    pid = int(profile_id or 0)
    if pid:
        get_profile(db_path, pid)
    label = _text(name or Path(str(filename)).stem, "Asset ka naam", 80)
    src = _text(source, "Source", 200, required=False)
    sha = hashlib.sha256(data).hexdigest()
    with core_db.connect(db_path) as con:
        if con.execute("SELECT id FROM lib_assets WHERE sha256 = ?", (sha,)).fetchone():
            raise LibraryDuplicate("Ye file pehle se library mein hai")
    folder = Path(library_dir) if library_dir else LIBRARY_DIR
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / ("%s_%s%s" % (sha[:12], _safe_stem(filename), ext))
    dest.write_bytes(data)
    with core_db.connect(db_path) as con:
        cur = con.execute(
            "INSERT INTO lib_assets (profile_id, kind, name, path, sha256, source, license, size_bytes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (pid, kind, label, str(dest), sha, src, lic, len(data), _now()))
        row = con.execute("SELECT * FROM lib_assets WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def add_asset(db_path, source_path, kind, license_text, owner_confirmed=False, **kwargs) -> dict:
    p = Path(source_path)
    if not p.is_file():
        raise LibraryError("File nahi mili: %s" % p)
    if p.stat().st_size > MAX_ASSET_BYTES:
        raise LibraryError("File bohat barhi hai (hadd %d MB)" % (MAX_ASSET_BYTES // (1024 * 1024)))
    return add_asset_bytes(db_path, p.name, p.read_bytes(), kind, license_text, owner_confirmed, **kwargs)


def list_assets(db_path, kind=None, profile_id=None) -> list:
    where, params = [], []
    if kind:
        where.append("kind = ?")
        params.append(_asset_kind(kind))
    if profile_id is not None:
        where.append("profile_id = ?")
        params.append(int(profile_id))
    sql = "SELECT * FROM lib_assets"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC"
    with core_db.connect(db_path) as con:
        return [dict(r) for r in con.execute(sql, params).fetchall()]


def delete_asset(db_path, asset_id, library_dir=None) -> bool:
    folder = (Path(library_dir) if library_dir else LIBRARY_DIR).resolve()
    with core_db.connect(db_path) as con:
        row = con.execute("SELECT * FROM lib_assets WHERE id = ?", (int(asset_id),)).fetchone()
        if row is None:
            raise LibraryNotFound("Asset nahi mili")
        con.execute("DELETE FROM lib_assets WHERE id = ?", (int(asset_id),))
    try:  # file sirf library folder ke andar se hatai jati hai
        target = Path(row["path"]).resolve()
        if target.is_file() and folder in target.parents:
            target.unlink()
    except OSError:
        pass
    return True


# ---------- Preview ----------
def preview_profile(db_path, profile_id, text, out_dir, *, synth_factory=None, duration_fn=None,
                    max_attempts=3, sleep=time.sleep) -> dict:
    """Profile ki awaaz ka chhota sample (asli Edge TTS, internet chahiye). Pronunciation rules lagte hain."""
    prof = get_profile(db_path, profile_id)
    spoken = apply_pronunciation(db_path, _text(text, "Text", 400), prof["language"], prof["id"])
    if synth_factory is None:
        from app.services import shayari_voice
        synth_factory = shayari_voice.make_synth
    duration_fn = duration_fn or tts.audio_duration
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tag = hashlib.sha1(("%s|%s|%s|%s" % (prof["voice"], prof["rate"], prof["pitch"], spoken)).encode("utf-8")).hexdigest()[:8]
    path = out / ("preview_%d_%s.mp3" % (prof["id"], tag))
    words = tts._synth_with_retry(synth_factory(prof["pitch"]), spoken, prof["voice"], prof["rate"], path,
                                  max_attempts, sleep)
    return {"path": str(path), "duration": round(duration_fn(path), 3), "voice": prof["voice"],
            "rate": prof["rate"], "pitch": prof["pitch"], "text": spoken, "words": len(words)}