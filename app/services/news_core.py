"""Task 107a: News aur Talk Show Studio ki bunyad.

Sirf logic: script model, validation, timing, lower-thirds aur ticker (ASS).
Koi Gemini, network ya FFmpeg nahi. Asli logon ki nakal ya jhoote quotes nahi.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ROLES = ("host", "anchor", "guest", "reporter")
MODES = ("factual", "fictional")
FORMATS = ("news", "talk_show")
MAX_SPEAKERS = 5
WORDS_PER_MINUTE = 150
MIN_LINE_SECONDS = 1.0
LINE_PAUSE = 0.4
LOWER_THIRD_SECONDS = 3.5
TICKER_SPEED_PX = 160
TICKER_MAX_EVENTS = 200

# Edge TTS ki asli awaazen (license UNVERIFIED, README ke mutabiq)
DEFAULT_VOICES = {
    "English": ["en-US-GuyNeural", "en-US-JennyNeural", "en-GB-RyanNeural",
                "en-GB-SoniaNeural", "en-US-AriaNeural"],
    "Urdu": ["ur-PK-AsadNeural", "ur-PK-UzmaNeural"],
    "Hindi": ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"],
}


class NewsScriptError(ValueError):
    pass


@dataclass
class Speaker:
    id: str
    name: str
    role: str = "host"
    title: str = ""
    voice: str = ""
    is_real_person: bool = False


@dataclass
class Line:
    speaker: str
    text: str
    source_ids: list = field(default_factory=list)
    is_claim: bool = False


@dataclass
class Source:
    id: str
    title: str
    url: str = ""


@dataclass
class NewsScript:
    title: str
    format: str = "news"
    mode: str = "fictional"
    language: str = "English"
    speakers: list = field(default_factory=list)
    lines: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    ticker: list = field(default_factory=list)


def clean_text(text) -> str:
    return " ".join(str(text or "").split())


def estimate_seconds(text) -> float:
    words = len(clean_text(text).split())
    return max(MIN_LINE_SECONDS, words / WORDS_PER_MINUTE * 60.0)


def label_text(script: NewsScript) -> str:
    return "FACTUAL" if script.mode == "factual" else "FICTIONAL"


def assign_voices(script: NewsScript) -> NewsScript:
    pool = DEFAULT_VOICES.get(script.language, DEFAULT_VOICES["English"])
    used = {s.voice for s in script.speakers if s.voice}
    free = [v for v in pool if v not in used] or list(pool)
    i = 0
    for s in script.speakers:
        if not s.voice:
            s.voice = free[i % len(free)]
            i += 1
    return script


def validate(script: NewsScript) -> list:
    """Masle ki list wapas karta hai (khali = theek)."""
    errs = []
    if not clean_text(script.title):
        errs.append("title khali hai")
    if script.format not in FORMATS:
        errs.append("format galat hai: " + str(script.format))
    if script.mode not in MODES:
        errs.append("mode galat hai: " + str(script.mode))
    ids = [s.id for s in script.speakers]
    if not ids:
        errs.append("kam az kam ek speaker chahiye")
    if len(ids) > MAX_SPEAKERS:
        errs.append("speakers " + str(MAX_SPEAKERS) + " se zyada nahi")
    if len(set(ids)) != len(ids):
        errs.append("speaker id dohrayi gayi")
    if script.format == "talk_show" and len(ids) < 2:
        errs.append("talk show mein kam az kam 2 speakers chahiye")
    for s in script.speakers:
        if not clean_text(s.name):
            errs.append("speaker " + s.id + " ka naam khali hai")
        if s.role not in ROLES:
            errs.append("speaker " + s.id + " ka role galat hai")
        if s.is_real_person:
            errs.append("asli shakhs ki nakal allowed nahi: " + s.name)
    if not script.lines:
        errs.append("script mein koi line nahi")
    src_ids = {s.id for s in script.sources}
    if script.mode == "factual" and not src_ids:
        errs.append("factual script mein kam az kam ek source chahiye")
    for n, ln in enumerate(script.lines, 1):
        if ln.speaker not in ids:
            errs.append("line " + str(n) + ": anjaan speaker " + str(ln.speaker))
        if not clean_text(ln.text):
            errs.append("line " + str(n) + ": text khali hai")
        if script.mode == "factual" and ln.is_claim:
            if not ln.source_ids:
                errs.append("line " + str(n) + ": claim ka source nahi")
            for sid in ln.source_ids:
                if sid not in src_ids:
                    errs.append("line " + str(n) + ": anjaan source " + str(sid))
    return errs


def assert_valid(script: NewsScript) -> None:
    errs = validate(script)
    if errs:
        raise NewsScriptError("; ".join(errs))


def timeline(script: NewsScript, pause: float = LINE_PAUSE) -> list:
    out, t = [], 0.0
    for i, ln in enumerate(script.lines):
        d = estimate_seconds(ln.text)
        out.append({"index": i, "speaker": ln.speaker,
                    "start": round(t, 3), "end": round(t + d, 3)})
        t += d + pause
    return out


def total_seconds(script: NewsScript) -> float:
    tl = timeline(script)
    return tl[-1]["end"] if tl else 0.0


def _tc(sec: float) -> str:
    cs = int(round(max(0.0, sec) * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return "%d:%02d:%02d.%02d" % (h, m, s, c)


def _esc(text) -> str:
    t = clean_text(text)
    return t.replace("\\", "/").replace("{", "(").replace("}", ")")


def build_ass(script: NewsScript, width: int = 1920, height: int = 1080,
              font: str = "Arial", tl=None, captions: bool = False) -> str:
    tl = tl if tl is not None else timeline(script)
    total = tl[-1]["end"] if tl else 1.0
    by_id = {s.id: s for s in script.speakers}
    head = [
        "[Script Info]", "ScriptType: v4.00+",
        "PlayResX: %d" % width, "PlayResY: %d" % height, "WrapStyle: 2", "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,"
        "BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
        "Style: Label,%s,34,&H00FFFFFF,&H000000FF,&H000000C0,&H00000000,1,0,0,0,100,100,0,0,3,8,0,7,40,40,40,1" % font,
        "Style: LowerName,%s,48,&H00FFFFFF,&H000000FF,&H00502010,&H00000000,1,0,0,0,100,100,0,0,3,10,0,1,80,80,170,1" % font,
        "Style: LowerTitle,%s,32,&H00DDDDDD,&H000000FF,&H00502010,&H00000000,0,0,0,0,100,100,0,0,3,8,0,1,80,80,110,1" % font,
        "Style: Ticker,%s,34,&H00FFFFFF,&H000000FF,&H00201008,&H00000000,0,0,0,0,100,100,0,0,3,10,0,7,0,0,0,1" % font,
        "", "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text",
    ]
    ev = []
    ev.append("Dialogue: 2,%s,%s,Label,,0,0,0,,%s" % (_tc(0), _tc(total), label_text(script)))
    prev = None
    for row in tl:
        if row["speaker"] != prev:
            sp = by_id.get(row["speaker"])
            if sp:
                end = min(row["end"], row["start"] + LOWER_THIRD_SECONDS)
                ev.append("Dialogue: 1,%s,%s,LowerName,,0,0,0,,%s" % (_tc(row["start"]), _tc(end), _esc(sp.name)))
                if clean_text(sp.title):
                    ev.append("Dialogue: 1,%s,%s,LowerTitle,,0,0,0,,%s" % (_tc(row["start"]), _tc(end), _esc(sp.title)))
            prev = row["speaker"]
    items = [_esc(t) for t in script.ticker if clean_text(t)]
    if items:
        text = "   |   ".join(items) + "   |   "
        tw = int(len(text) * 34 * 0.55)
        one_pass = (width + tw) / float(TICKER_SPEED_PX)
        y = height - 70
        t, n = 0.0, 0
        while t < total and n < TICKER_MAX_EVENTS:
            end = min(total, t + one_pass)
            ev.append("Dialogue: 0,%s,%s,Ticker,,0,0,0,,{\\move(%d,%d,%d,%d)}%s" % (
                _tc(t), _tc(end), width, y, -tw, y, text))
            t += one_pass
            n += 1
    if captions:
        import textwrap
        idx = next(i for i, h in enumerate(head) if h.startswith("Style: Ticker"))
        head.insert(idx + 1, "Style: Cap,%s,40,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,3,6,0,2,200,200,250,1" % font)
        for row in tl:
            txt = clean_text(script.lines[row["index"]].text)
            wrapped = "\\N".join(textwrap.wrap(_esc(txt), 56))
            ev.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s" % (_tc(row["start"]), _tc(row["end"]), wrapped))
    return "\n".join(head + ev) + "\n"


def to_dict(script: NewsScript) -> dict:
    return asdict(script)


def _pick(cls, d: dict) -> dict:
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in d.items() if k in names}


def from_dict(d: dict) -> NewsScript:
    base = _pick(NewsScript, d)
    base["speakers"] = [Speaker(**_pick(Speaker, s)) for s in d.get("speakers", [])]
    base["lines"] = [Line(**_pick(Line, s)) for s in d.get("lines", [])]
    base["sources"] = [Source(**_pick(Source, s)) for s in d.get("sources", [])]
    base["ticker"] = list(d.get("ticker", []))
    return NewsScript(**base)


def save(script: NewsScript, path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(to_dict(script), ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def load(path) -> NewsScript:
    return from_dict(json.loads(Path(path).read_text(encoding="utf-8")))