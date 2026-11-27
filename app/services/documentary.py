"""Documentary Studio (Task 108): templates + sources report. Long-form pipeline reuse hoti hai."""
import json
from pathlib import Path

from app.services.long_script import SeriesStyle

SOURCES_FILE = "documentary_sources.json"
DEFAULT_TEMPLATE = "science"

_RULES = " Never invent quotes, statistics or names; speak in general terms when unsure."

TEMPLATES = {
    "history": {
        "label": "History",
        "description": "Waqiyat tarteeb se: wajah, natija aur asar. Mutawazin nazariya.",
        "narrator": "calm, authoritative historian-style documentary narrator",
        "tone": "chronological, vivid but balanced; explain causes and consequences; present competing "
                "interpretations fairly; avoid judging people of the past by modern standards." + _RULES,
        "audience": "general viewers curious about history",
    },
    "science": {
        "label": "Science",
        "description": "Science ke concepts saaf misalon ke saath, asaan se mushkil tak.",
        "narrator": "curious, clear science-documentary narrator",
        "tone": "build understanding step by step with everyday analogies; separate established science "
                "from open questions; never overstate certainty." + _RULES,
        "audience": "curious general viewers with no science background",
    },
    "tech": {
        "label": "Technology",
        "description": "Technology kaise kaam karti hai, kyun bani, aur asar kya hai.",
        "narrator": "sharp, friendly technology explainer narrator",
        "tone": "explain how it works, why it matters and its trade-offs; avoid hype and marketing language; "
                "mention limits honestly." + _RULES,
        "audience": "everyday users and beginners interested in technology",
    },
    "biography": {
        "label": "Biography",
        "description": "Kisi shakhsiyat ki zindagi: shuruaat, mod, kaamyabiyan aur virasat.",
        "narrator": "warm, respectful biographical documentary narrator",
        "tone": "tell the life as a story with turning points; stick to well-documented events; no private "
                "speculation, no invented dialogue or quotes, no defamatory claims." + _RULES,
        "audience": "general viewers interested in people and their impact",
    },
}


def list_templates() -> list[dict]:
    return [{"key": k, "label": v["label"], "description": v["description"]} for k, v in TEMPLATES.items()]


def normalize_template(key) -> str:
    k = (key or DEFAULT_TEMPLATE).strip().lower()
    if k not in TEMPLATES:
        raise ValueError(f"Template '{key}' maujood nahi (history, science, tech, biography)")
    return k


def style_for(key, name: str = "") -> SeriesStyle:
    t = TEMPLATES[normalize_template(key)]
    return SeriesStyle(name=name, narrator=t["narrator"], tone=t["tone"], audience=t["audience"])


def build_sources(run_dir) -> dict:
    """long_research.json se sources ki report. File na ho to available=False."""
    f = Path(run_dir) / "long_research.json"
    try:
        raw = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        raw = None
    if not raw:
        return {"available": False, "links": [], "publishers": [], "chapters": [], "grounded": False,
                "warnings": ["Research file nahi mili"]}
    chapters, pubs = [], set()
    for c in raw.get("chapters", []):
        facts = []
        for x in c.get("facts", []):
            src = (x.get("source") or "").strip()
            if src:
                pubs.add(src)
            facts.append({"fact": x.get("fact", ""), "source": src})
        chapters.append({"index": c.get("index"), "facts": facts})
    return {"available": True, "grounded": bool(raw.get("grounded")), "links": list(raw.get("sources") or []),
            "publishers": sorted(pubs), "chapters": chapters, "warnings": list(raw.get("warnings") or [])}


def sources_text(data: dict) -> str:
    """Description ya notes mein lagane ke liye chhota sources text."""
    lines = []
    if data.get("links"):
        lines.append("Sources:")
        lines += [f"- {x}" for x in data["links"][:12]]
    elif data.get("publishers"):
        lines.append("Sources: " + ", ".join(data["publishers"][:12]))
    return "\n".join(lines)


def save_sources(run_dir) -> dict:
    data = build_sources(run_dir)
    data["text"] = sources_text(data)
    Path(run_dir).mkdir(parents=True, exist_ok=True)
    (Path(run_dir) / SOURCES_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data