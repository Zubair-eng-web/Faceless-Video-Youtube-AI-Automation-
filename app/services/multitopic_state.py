"""Multi-Topic builder: plan + outline ki state, edit aur approval. Approve se pehle generation nahi chalti."""
import hashlib
import json
from pathlib import Path

from app.services import multitopic as mt
from app.services.multitopic_ai import MultiOutline

STATE_FILE = "multi_state.json"


class NotApprovedError(RuntimeError):
    pass


def new_state(plan, language="English"):
    """plan = multitopic.build_plan(...) ka natija. Outline abhi nahi, approval abhi nahi."""
    return {"main_topic": plan["main_topic"], "minutes": plan["minutes"], "language": language,
            "topics": [{"title": t["title"], "seconds": int(t["seconds"])} for t in plan["topics"]],
            "outline": None, "approved": False, "signature": None}


def plan_of(state):
    return {"main_topic": state["main_topic"], "minutes": state["minutes"],
            "topics": [{"title": t["title"], "seconds": t["seconds"], "words": mt.words_for(t["seconds"])}
                       for t in state["topics"]]}


def signature(state):
    body = {"main_topic": state["main_topic"], "minutes": state["minutes"], "language": state.get("language"),
            "topics": state["topics"], "outline": state.get("outline")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _touch(state):
    state["approved"] = False
    state["signature"] = None
    return state


def load_state(run_dir):
    f = Path(run_dir) / STATE_FILE
    try:
        data = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_state(run_dir, state):
    run = Path(run_dir)
    run.mkdir(parents=True, exist_ok=True)
    tmp = run / (STATE_FILE + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(run / STATE_FILE)
    return state


def set_outline(state, outline):
    """Naya outline (MultiOutline ya dict). Topics plan se match hone chahiye."""
    data = outline.model_dump() if hasattr(outline, "model_dump") else dict(outline)
    outline = MultiOutline.model_validate(data)
    if [t.title for t in outline.topics] != [t["title"] for t in state["topics"]]:
        raise ValueError("Outline ke topics plan se match nahi karte")
    state["outline"] = outline.model_dump()
    return _touch(state)


def update_plan(state, topics, durations):
    """Topics aur unka waqt badalna. Naam badle to outline hat jati hai; approval hamesha hat jati hai."""
    topics = mt.clean_topics(topics)
    err = mt.validate_plan(topics, list(durations), state["minutes"])
    if err:
        raise ValueError(err)
    old = [t["title"] for t in state["topics"]]
    state["topics"] = [{"title": t, "seconds": int(s)} for t, s in zip(topics, durations)]
    if old != topics:
        state["outline"] = None
    return _touch(state)


def edit_outline(state, title=None, hook=None):
    if not state.get("outline"):
        raise ValueError("Pehle outline banayein")
    if title is not None:
        if not " ".join(str(title).split()):
            raise ValueError("Title khali nahi ho sakta")
        state["outline"]["title"] = " ".join(str(title).split())
    if hook is not None:
        state["outline"]["hook"] = " ".join(str(hook).split())
    return _touch(state)


def edit_outline_topic(state, index, summary=None, key_points=None):
    if not state.get("outline"):
        raise ValueError("Pehle outline banayein")
    topics = state["outline"]["topics"]
    if not 0 <= index < len(topics):
        raise IndexError("Topic number galat hai")
    if summary is not None:
        topics[index]["summary"] = " ".join(str(summary).split())
    if key_points is not None:
        pts = [" ".join(str(p).split()) for p in key_points]
        pts = [p for p in pts if p]
        if not pts:
            raise ValueError("Kam az kam 1 key point chahiye")
        topics[index]["key_points"] = pts
    return _touch(state)


def approve(state):
    """Approve sirf tab jab plan theek ho aur outline maujood aur match kare."""
    err = mt.validate_plan([t["title"] for t in state["topics"]], [t["seconds"] for t in state["topics"]],
                           state["minutes"])
    if err:
        raise ValueError(err)
    if not state.get("outline"):
        raise ValueError("Approve se pehle outline banayein")
    if [t["title"] for t in state["outline"]["topics"]] != [t["title"] for t in state["topics"]]:
        raise ValueError("Outline ke topics plan se match nahi karte")
    state["approved"] = True
    state["signature"] = signature(state)
    return state


def is_approved(state):
    return bool(state) and bool(state.get("approved")) and state.get("signature") == signature(state)


def require_approved(run_dir):
    """Generation se pehle: approved state wapas deta hai, warna NotApprovedError."""
    state = load_state(run_dir)
    if not is_approved(state):
        raise NotApprovedError("Outline abhi approve nahi hui. Pehle outline dekh kar approve karein.")
    return state