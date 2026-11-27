"""Task 107b: Gemini se news / talk show script.

Factual mode sirf user ke diye sources se likhta hai (sources Gemini nahi banata).
Fictional mode mein sab log aur waqiaat farzi hote hain. Validation fail ho to ek dafa
galtiyan bata kar dobara koshish.
"""
from __future__ import annotations

import re

from pydantic import BaseModel, Field

from app.services import news_core as nc

SYSTEM = ("You write scripts for short news bulletins and talk shows. Return valid JSON for the given schema. "
          "Never invent facts when a factual script is requested: use only the supplied sources.")
MAX_SOURCES = 8
EXCERPT_CHARS = 1500
MAX_MINUTES = 10


class GenSpeaker(BaseModel):
    id: str
    name: str
    role: str = "host"
    title: str = ""
    is_real_person: bool = False


class GenLine(BaseModel):
    speaker: str
    text: str
    source_ids: list[str] = Field(default_factory=list)
    is_claim: bool = False


class GenScript(BaseModel):
    title: str
    speakers: list[GenSpeaker] = Field(default_factory=list)
    lines: list[GenLine] = Field(default_factory=list)
    ticker: list[str] = Field(default_factory=list)


def normalize_sources(raw):
    """(Source list, {id: excerpt}). Title ke baghair source chhor diya jata hai."""
    out, excerpts = [], {}
    for s in list(raw or [])[:MAX_SOURCES]:
        d = s if isinstance(s, dict) else s.model_dump()
        title = nc.clean_text(d.get("title"))
        if not title:
            continue
        sid = "s%d" % (len(out) + 1)
        out.append(nc.Source(sid, title, nc.clean_text(d.get("url"))))
        excerpts[sid] = nc.clean_text(d.get("text"))[:EXCERPT_CHARS]
    return out, excerpts


def build_prompt(topic, fmt, mode, language, minutes, n_speakers, sources, excerpts, fixes=None):
    words = int(minutes * nc.WORDS_PER_MINUTE)
    kind = "a talk show conversation" if fmt == "talk_show" else "a news bulletin"
    p = ["Write " + kind + " about: " + topic,
         "Spoken language: " + language + ". Target about " + str(words) + " words in total. "
         "Each line 12 to 35 words. Use exactly " + str(n_speakers) + " speakers.",
         "Speaker roles allowed: host, anchor, guest, reporter. Give each speaker a short id (letters/digits), "
         "a name and a short on-screen title. Also give 3 to 6 short ticker headlines."]
    if mode == "factual":
        p.append("MODE: FACTUAL. Use ONLY the sources below. Every line that states a fact must set "
                 "is_claim=true and list the source ids it relies on in source_ids. Do not add facts, numbers, "
                 "names or quotes that are not in the sources. Speakers are presenters only: set "
                 "is_real_person=false and do not name real people as presenters.")
        for s in sources:
            p.append("SOURCE " + s.id + ": " + s.title + ("\n" + excerpts.get(s.id, "")))
    else:
        p.append("MODE: FICTIONAL. Every person, organisation, place and event must be invented. "
                 "Do NOT use names of real people, real companies or real events, and do not attribute quotes to "
                 "real people. Set is_real_person=false for all speakers. Set is_claim=false and source_ids=[].")
    if fixes:
        p.append("Fix these problems from the previous attempt: " + "; ".join(fixes[:8]))
    return "\n".join(p)


def _sid(raw, i):
    s = re.sub(r"\W+", "", str(raw or ""))[:12]
    return s or "sp%d" % (i + 1)


def to_script(res, topic, fmt, mode, language, sources):
    known = {s.id for s in sources}
    speakers = []
    for i, g in enumerate(res.speakers):
        role = g.role if g.role in nc.ROLES else ("host" if i == 0 else "guest")
        speakers.append(nc.Speaker(_sid(g.id, i), nc.clean_text(g.name), role,
                                   nc.clean_text(g.title), "", bool(g.is_real_person)))
    lines = []
    for g in res.lines:
        sids = [x for x in g.source_ids if x in known] if mode == "factual" else []
        lines.append(nc.Line(_sid(g.speaker, 0), nc.clean_text(g.text), sids,
                             bool(g.is_claim) or bool(sids)))
    ticker = [nc.clean_text(t) for t in res.ticker if nc.clean_text(t)][:8]
    return nc.NewsScript(title=nc.clean_text(res.title) or topic, format=fmt, mode=mode, language=language,
                         speakers=speakers, lines=lines, sources=list(sources), ticker=ticker)


def generate_script(client, topic, fmt="news", mode="fictional", language="English", minutes=3,
                    speakers=2, sources=None, attempts=2):
    topic = nc.clean_text(topic)
    if not topic:
        raise nc.NewsScriptError("topic khali hai")
    if fmt not in nc.FORMATS:
        raise nc.NewsScriptError("format galat hai")
    if mode not in nc.MODES:
        raise nc.NewsScriptError("mode galat hai")
    if language not in nc.DEFAULT_VOICES:
        raise nc.NewsScriptError("language abhi supported nahi: " + str(language))
    minutes = max(1, min(int(minutes), MAX_MINUTES))
    n = max(2 if fmt == "talk_show" else 1, min(int(speakers), nc.MAX_SPEAKERS))
    srcs, ex = normalize_sources(sources)
    if mode == "factual":
        if not srcs:
            raise nc.NewsScriptError("factual script ke liye kam az kam ek source (title ke saath) chahiye")
        if any(not ex.get(s.id) for s in srcs):
            raise nc.NewsScriptError("har source ka text bhi chahiye (Gemini sirf wahi use karta hai)")
    fixes, last = None, []
    for _ in range(max(1, attempts)):
        res = client.generate_json(build_prompt(topic, fmt, mode, language, minutes, n, srcs, ex, fixes),
                                   GenScript, system=SYSTEM, temperature=0.7)
        script = to_script(res, topic, fmt, mode, language, srcs)
        last = nc.validate(script)
        if not last:
            nc.assign_voices(script)
            return script
        fixes = last
    raise nc.NewsScriptError("Script validation fail: " + "; ".join(last[:6]))