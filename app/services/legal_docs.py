"""Task 113: privacy/terms templates, third-party notice, data export/delete.

Ye qanooni mashwara nahi, sirf templates hain. Publish se pehle khud ya
wakeel se dekh lein.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SENSITIVE = ("token", "secret", "password", "api_key", "refresh")

THIRD_PARTY = [
    {"name": "Google Gemini API", "use": "Script, SEO, fact-check, images",
     "license": "Google AI terms", "url": "https://ai.google.dev/gemini-api/terms"},
    {"name": "YouTube Data API v3", "use": "Upload, analytics, captions, comments",
     "license": "YouTube API Services Terms",
     "url": "https://developers.google.com/youtube/terms/api-services-terms-of-service"},
    {"name": "Pixabay", "use": "Stock clips", "license": "Pixabay Content License",
     "url": "https://pixabay.com/service/license-summary/"},
    {"name": "Pexels", "use": "Stock clips", "license": "Pexels License",
     "url": "https://www.pexels.com/license/"},
    {"name": "edge-tts (Microsoft Edge voices)", "use": "Voiceover",
     "license": "UNVERIFIED for commercial use: Microsoft ke terms check karein",
     "url": "https://github.com/rany2/edge-tts"},
    {"name": "Supabase", "use": "Login (optional)", "license": "Supabase terms",
     "url": "https://supabase.com/terms"},
    {"name": "FFmpeg", "use": "Video editing", "license": "LGPL/GPL (build par depend)",
     "url": "https://ffmpeg.org/legal.html"},
    {"name": "FastAPI / Uvicorn", "use": "Backend", "license": "MIT / BSD-3", "url": "https://fastapi.tiangolo.com/"},
    {"name": "Streamlit", "use": "Dashboard", "license": "Apache-2.0", "url": "https://streamlit.io/"},
    {"name": "Pillow", "use": "Thumbnails", "license": "HPND", "url": "https://python-pillow.org/"},
    {"name": "NumPy", "use": "Music synthesis", "license": "BSD-3", "url": "https://numpy.org/"},
    {"name": "APScheduler", "use": "Scheduler", "license": "MIT", "url": "https://apscheduler.readthedocs.io/"},
    {"name": "Music (assets/music)", "use": "Background music",
     "license": "assets/music/LICENSES.md dekhein", "url": ""},
    {"name": "Fonts (assets/fonts)", "use": "Captions, thumbnails",
     "license": "Har font ka license khud check karein", "url": ""},
]


def third_party_notice() -> str:
    lines = ["# Third-party notices", "",
             "Package ya service ke license badal sakte hain. Publish se pehle original source dekhein.", ""]
    for t in THIRD_PARTY:
        lines.append("## %s" % t["name"])
        lines.append("- Use: %s" % t["use"])
        lines.append("- License/terms: %s" % t["license"])
        if t["url"]:
            lines.append("- Link: %s" % t["url"])
        lines.append("")
    return "\n".join(lines)


def privacy_template(owner: str = "[OWNER NAME]", contact: str = "[CONTACT EMAIL]") -> str:
    return "\n".join([
        "# Privacy Policy (TEMPLATE)", "",
        "Template only, qanooni mashwara nahi.", "",
        "Owner: %s | Contact: %s" % (owner, contact), "",
        "## Hum kya data rakhte hain",
        "- Account email (agar login on ho)",
        "- Topics, scripts, videos, thumbnails aur settings",
        "- YouTube connection tokens (local, encrypted store)",
        "- Usage counters (Gemini requests, upload quota)", "",
        "## Third-party services jin ko data jata hai",
        "- Google Gemini: prompts aur script text",
        "- Pixabay/Pexels: search keywords",
        "- Microsoft Edge TTS: voiceover ka text",
        "- YouTube API: upload ki hui video aur metadata",
        "- Supabase: login (agar on ho)", "",
        "## Retention aur delete",
        "- Data tab tak rehta hai jab tak aap delete na karein.",
        "- Export aur delete ke liye: python -m scripts.legal_docs export / delete", "",
        "## Rabta", "Sawal ke liye: %s" % contact, "",
    ])


def terms_template(owner: str = "[OWNER NAME]", contact: str = "[CONTACT EMAIL]") -> str:
    return "\n".join([
        "# Terms of Use (TEMPLATE)", "",
        "Template only, qanooni mashwara nahi.", "",
        "Owner: %s | Contact: %s" % (owner, contact), "",
        "1. Aap sirf wahi content use karein jis ke aap ke paas haq ya license hain.",
        "2. AI se bana content ghalat ho sakta hai. Publish se pehle khud review karein.",
        "3. Monetization, views ya copyright claim se bachne ki koi guarantee nahi.",
        "4. Third-party services (Gemini, YouTube, Pixabay, Pexels, Edge TTS) ke apne terms hain.",
        "5. Synthetic ya AI content ka disclosure YouTube ke rules ke mutabiq karein.",
        "6. Service jaisi hai waisi di jati hai; nuqsan ki zimmedari limit hai (wakeel se likhwayen).",
        "7. Terms badal sakte hain; naya version is page par aayega.", "",
        "Rabta: %s" % contact, "",
    ])


def write_all(out_dir: str = "docs/legal", owner: str = "[OWNER NAME]", contact: str = "[CONTACT EMAIL]") -> list[str]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "PRIVACY_TEMPLATE.md": privacy_template(owner, contact),
        "TERMS_TEMPLATE.md": terms_template(owner, contact),
        "THIRD_PARTY_NOTICES.md": third_party_notice(),
    }
    paths = []
    for name, text in files.items():
        p = out / name
        p.write_text(text, encoding="utf-8")
        paths.append(str(p))
    return paths


def _tables(con) -> list[str]:
    rows = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def _cols(con, table: str) -> list[str]:
    return [r[1] for r in con.execute('PRAGMA table_info("%s")' % table).fetchall()]


def _clean(v):
    if isinstance(v, (bytes, bytearray)):
        return "<%d bytes>" % len(v)
    return v


def export_data(db_path: str, out_path: str, user_id=None) -> dict:
    if not Path(db_path).exists():
        raise FileNotFoundError(db_path)
    con = sqlite3.connect(db_path)
    try:
        data: dict[str, list] = {}
        for t in _tables(con):
            cols = _cols(con, t)
            keep = [c for c in cols if not any(s in c.lower() for s in SENSITIVE)]
            if not keep:
                continue
            sel = ", ".join('"%s"' % c for c in keep)
            if user_id is not None:
                if "user_id" not in cols:
                    continue
                rows = con.execute('SELECT %s FROM "%s" WHERE user_id=?' % (sel, t), (user_id,)).fetchall()
            else:
                rows = con.execute('SELECT %s FROM "%s"' % (sel, t)).fetchall()
            data[t] = [{c: _clean(v) for c, v in zip(keep, r)} for r in rows]
    finally:
        con.close()
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return {t: len(rows) for t, rows in data.items()}


def delete_user_data(db_path: str, user_id, dry_run: bool = True) -> dict:
    if not str(user_id or "").strip():
        raise ValueError("user_id zaroori hai")
    if not Path(db_path).exists():
        raise FileNotFoundError(db_path)
    con = sqlite3.connect(db_path)
    counts: dict[str, int] = {}
    try:
        for t in _tables(con):
            if "user_id" not in _cols(con, t):
                continue
            n = con.execute('SELECT COUNT(*) FROM "%s" WHERE user_id=?' % t, (user_id,)).fetchone()[0]
            if n:
                counts[t] = n
                if not dry_run:
                    con.execute('DELETE FROM "%s" WHERE user_id=?' % t, (user_id,))
        if not dry_run:
            con.commit()
    finally:
        con.close()
    return counts