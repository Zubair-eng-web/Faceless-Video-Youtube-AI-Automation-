"""Multi-Topic builder: AI suggestions, complexity ke hisaab se waqt, aur outline preview.
Maujooda Gemini client use hota hai (client parameter), koi alag key nahi."""
import json
from pathlib import Path

from pydantic import BaseModel, Field

from app.services import multitopic as mt

OUTLINE_FILE = "multi_outline.json"

SYSTEM = ("You are a senior documentary planner for long educational YouTube videos. "
          "Use only well-established facts. Be specific and concrete.")


class Suggestions(BaseModel):
    topics: list[str] = Field(default_factory=list)


class TopicWeight(BaseModel):
    topic: str
    complexity: int = 3
    importance: int = 3


class Weights(BaseModel):
    items: list[TopicWeight] = Field(default_factory=list)


class OutlineTopic(BaseModel):
    title: str
    summary: str = ""
    key_points: list[str] = Field(default_factory=list)


class MultiOutline(BaseModel):
    title: str
    hook: str = ""
    topics: list[OutlineTopic] = Field(default_factory=list)


def suggest_topics(client, main_topic, n=5, existing=(), language="English"):
    """Naye subtopics (maujooda se alag). n tak, 1 request."""
    main_topic = " ".join(str(main_topic or "").split())
    if not main_topic:
        raise ValueError("Pehle main topic likhein")
    n = max(1, min(int(n), mt.MAX_TOPICS))
    have = mt.clean_topics(existing)
    prompt = (f"Main video topic: {main_topic}\nLanguage: {language}\n"
              f"Suggest {n} different subtopics that together tell one connected story, in logical order. "
              "Each is a short specific title (3 to 8 words), not overlapping.\n"
              + (f"Do NOT repeat these: {'; '.join(have)}\n" if have else ""))
    res = client.generate_json(prompt, Suggestions, system=SYSTEM, temperature=0.8)
    seen = {t.lower() for t in have}
    out = []
    for t in mt.clean_topics(res.topics, limit=50):
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:n]


def score(item):
    """Complexity aur importance (1-5) se weight; hadd ke andar."""
    c = max(1, min(5, int(item.complexity)))
    i = max(1, min(5, int(item.importance)))
    return float(c + i)


def weigh_topics(client, main_topic, topics):
    """Har topic ka weight (lambai ka hissa). AI fail ho ya adhura ho to barabar."""
    topics = mt.clean_topics(topics)
    equal = [1.0] * len(topics)
    if len(topics) <= 1:
        return equal
    prompt = (f"Main video topic: {main_topic}\nSubtopics:\n" + "\n".join(f"- {t}" for t in topics) +
              "\nFor each subtopic give complexity (1 = simple, 5 = needs long explanation) and importance "
              "(1 = minor, 5 = central). Return every subtopic exactly as written.")
    try:
        res = client.generate_json(prompt, Weights, system=SYSTEM, temperature=0.3)
    except Exception:  # noqa: BLE001
        return equal
    by = {w.topic.strip().lower(): w for w in res.items}
    if not all(t.lower() in by for t in topics):
        return equal
    return [score(by[t.lower()]) for t in topics]


def smart_plan(client, main_topic, topics, total_minutes):
    """Plan banata hai: AI weights se waqt baantta hai (total hamesha barabar)."""
    topics = mt.clean_topics(topics)
    return mt.build_plan(main_topic, topics, total_minutes, weights=weigh_topics(client, main_topic, topics))


def outline_prompt(plan, language="English"):
    rows = "\n".join(f"{i + 1}. {t['title']} (about {mt.fmt(t['seconds'])} minutes of narration)"
                     for i, t in enumerate(plan["topics"]))
    return (f"Plan one connected {plan['minutes']}-minute educational YouTube video about: {plan['main_topic']}\n"
            f"Language of title, hook and summaries: {language}.\nTopics in this exact order:\n{rows}\n\n"
            "Give: title (specific, honest), hook (first 1 to 2 spoken sentences), and for EVERY topic in the same "
            "order: title exactly as given, a 1 to 2 sentence summary, and 3 to 5 key_points (concrete facts). "
            "Topics must flow into each other as one story and must not repeat each other's points.")


def build_outline(client, plan, language="English", run_dir=None, force=False):
    """Outline preview. run_dir ho aur file pehle se ho to Gemini dobara nahi chalta (force=True se naya)."""
    path = Path(run_dir) / OUTLINE_FILE if run_dir else None
    if path and path.is_file() and not force:
        try:
            old = MultiOutline.model_validate_json(path.read_text(encoding="utf-8"))
            if [t.title for t in old.topics] == [t["title"] for t in plan["topics"]]:
                return old
        except (OSError, ValueError):
            pass
    res = client.generate_json(outline_prompt(plan, language), MultiOutline, system=SYSTEM, temperature=0.7)
    by = {t.title.strip().lower(): t for t in res.topics}
    topics = []
    for i, t in enumerate(plan["topics"]):
        got = by.get(t["title"].lower()) or (res.topics[i] if i < len(res.topics) else None)
        topics.append(OutlineTopic(title=t["title"], summary=getattr(got, "summary", ""),
                                   key_points=list(getattr(got, "key_points", []) or [])))
    outline = MultiOutline(title=res.title or plan["main_topic"], hook=res.hook, topics=topics)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(outline.model_dump_json(indent=2), encoding="utf-8")
    return outline