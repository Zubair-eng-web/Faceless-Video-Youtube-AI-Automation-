"""Topic research scoring, title suggestions, research history (SQLite research_items).
Score heuristic hai (trend overlap, novelty, title length); views ki prediction nahi."""
import re
import sqlite3
from datetime import datetime

from pydantic import BaseModel

TITLE_MAX = 100
TITLE_GOOD = 70


class TitleList(BaseModel):
    titles: list[str]


def _words(text):
    return set(re.findall(r"\w+", (text or "").lower()))


def _jacc(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0



def _title_of(x) -> str:
    """Object ka .title ya seedha string. str ka apna .title() method nahi."""
    if isinstance(x, str):
        return x
    return str(getattr(x, "title", None) or x)


def score_topic(title, trends, own_titles) -> dict:
    w = _words(title)
    if not w:
        return {"score": 0, "trend_match": 0.0, "duplicate_risk": 0.0, "trend_data": bool(trends)}
    trend = max((_jacc(w, _words(t)) for t in trends), default=0.0)
    dup = max((_jacc(w, _words(t)) for t in own_titles), default=0.0)
    score = 40
    if trends:
        score += round(35 * min(1.0, trend * 2.5))
    score += round(15 * (1 - dup))
    if dup >= 0.8:
        score -= 30
    if 20 <= len(title) <= TITLE_GOOD:
        score += 10
    return {"score": max(0, min(100, score)), "trend_match": round(trend, 2),
            "duplicate_risk": round(dup, 2), "trend_data": bool(trends)}


def _connect(path):
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    return con


def init_research(path) -> None:
    con = _connect(path)
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS research_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, niche TEXT, language TEXT, topic TEXT NOT NULL,
            score INTEGER, trend_match REAL, duplicate_risk REAL, trend_data INTEGER, created_at TEXT)""")
        con.commit()
    finally:
        con.close()


def list_items(path, limit=100) -> list:
    con = _connect(path)
    try:
        return [dict(r) for r in con.execute(
            "SELECT * FROM research_items ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    finally:
        con.close()


def run_research(path, niche, language, client, own_titles, trend_fn=None, suggest_fn=None) -> dict:
    """1 Gemini request (suggest_topics). Trend fail ho to bina trends ke chalta hai."""
    if trend_fn is None:
        from app.services.trends import trend_titles as trend_fn
    if suggest_fn is None:
        from app.agents.research_agent import suggest_topics as suggest_fn
    try:
        trends = list(trend_fn(niche, language) or [])
    except Exception:  # noqa: BLE001
        trends = []
    trends = [_title_of(t) for t in trends]
    topics = suggest_fn(niche, client, count=5, language=language, **({"trends": trends} if trends else {}))
    items = []
    con = _connect(path)
    try:
        for t in topics:
            title = _title_of(t).strip()
            if not title:
                continue
            s = score_topic(title, trends, own_titles)
            con.execute("INSERT INTO research_items (niche, language, topic, score, trend_match, duplicate_risk, "
                        "trend_data, created_at) VALUES (?,?,?,?,?,?,?,?)",
                        (niche, language, title, s["score"], s["trend_match"], s["duplicate_risk"],
                         int(s["trend_data"]), datetime.now().isoformat(timespec="seconds")))
            items.append(dict(s, topic=title))
        con.commit()
    finally:
        con.close()
    items.sort(key=lambda x: x["score"], reverse=True)
    return {"items": items, "trends_found": len(trends)}


def title_suggestions(topic, client, language="English", count=6) -> list:
    prompt = (f"Suggest {count} YouTube video titles in {language} for the topic: {topic}. "
              "Clear, specific, curiosity-driven, no clickbait lies, under 70 characters each.")
    res = client.generate_json(prompt, TitleList, system="You are a YouTube title editor.", temperature=0.8)
    seen, out = set(), []
    for t in res.titles:
        t = " ".join(str(t).split())
        key = t.lower()
        if not t or key in seen:
            continue
        seen.add(key)
        out.append({"title": t[:TITLE_MAX], "length": len(t), "ok": len(t) <= TITLE_GOOD})
    return out