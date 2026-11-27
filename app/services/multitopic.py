"""Multi-Topic builder: subtopics aur unka waqt (seconds). Sirf hisaab, Gemini ya API nahi."""
MIN_TOPICS = 1
MAX_TOPICS = 8
DURATIONS = (10, 15, 20)  # minutes
MIN_TOPIC_SECONDS = 60
WORDS_PER_MINUTE = 150


def clean_topics(topics, limit=MAX_TOPICS):
    """Khali aur dohraye hue (bade-chhote harf ignore) topics hata kar, limit tak."""
    out, seen = [], set()
    for t in topics or []:
        t = " ".join(str(t).split())
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:limit]


def add_topic(topics, text):
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("Topic khali hai")
    if len(topics) >= MAX_TOPICS:
        raise ValueError(f"Zyada se zyada {MAX_TOPICS} topics ho sakte hain")
    if text.lower() in {t.lower() for t in topics}:
        raise ValueError("Ye topic pehle se hai")
    return list(topics) + [text]


def remove_topic(topics, index):
    if len(topics) <= MIN_TOPICS:
        raise ValueError(f"Kam az kam {MIN_TOPICS} topic zaroori hai")
    if not 0 <= index < len(topics):
        raise IndexError("Topic number galat hai")
    return [t for i, t in enumerate(topics) if i != index]


def edit_topic(topics, index, text):
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("Topic khali hai")
    if not 0 <= index < len(topics):
        raise IndexError("Topic number galat hai")
    others = {t.lower() for i, t in enumerate(topics) if i != index}
    if text.lower() in others:
        raise ValueError("Ye topic pehle se hai")
    out = list(topics)
    out[index] = text
    return out


def move_topic(items, index, delta):
    """Topic (ya uska waqt) delta jagah aage/peeche. Hadd par rukta hai."""
    j = index + delta
    if not 0 <= index < len(items):
        raise IndexError("Topic number galat hai")
    if not 0 <= j < len(items):
        return list(items)
    out = list(items)
    out[index], out[j] = out[j], out[index]
    return out


def allocate(total_seconds, weights, min_seconds=MIN_TOPIC_SECONDS):
    """Total waqt weights ke hisaab se baantna. Jod hamesha total ke barabar, har topic kam az kam min."""
    n = len(weights)
    if n == 0:
        raise ValueError("Koi topic nahi")
    total = int(total_seconds)
    mn = min(int(min_seconds), total // n)
    w = [float(x) if float(x) > 0 else 1.0 for x in weights]
    spare = total - mn * n
    raw = [spare * x / sum(w) for x in w]
    base = [int(r) for r in raw]
    left = spare - sum(base)
    order = sorted(range(n), key=lambda i: raw[i] - base[i], reverse=True)
    for i in order[:left]:
        base[i] += 1
    return [mn + b for b in base]


def adjust(durations, index, new_seconds, min_seconds=MIN_TOPIC_SECONDS):
    """Ek topic ka waqt badalna; farq baqi topics se unke hisaab se lena/dena. Total nahi badalta."""
    n = len(durations)
    if not 0 <= index < n:
        raise IndexError("Topic number galat hai")
    total = sum(durations)
    if n == 1:
        return [total]
    mn = min(int(min_seconds), total // n)
    new = max(mn, min(int(new_seconds), total - mn * (n - 1)))
    rest = allocate(total - new, [d for i, d in enumerate(durations) if i != index], mn)
    it = iter(rest)
    return [new if i == index else next(it) for i in range(n)]


def words_for(seconds, wpm=WORDS_PER_MINUTE):
    return int(round(seconds * wpm / 60))


def fmt(seconds):
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


def validate_plan(topics, durations, total_minutes):
    """Galti ka message, sab theek ho to None."""
    if total_minutes not in DURATIONS:
        return f"Duration {', '.join(str(d) for d in DURATIONS)} minute mein se chunein"
    if not MIN_TOPICS <= len(topics) <= MAX_TOPICS:
        return f"Topics {MIN_TOPICS} se {MAX_TOPICS} tak hone chahiye"
    if len(durations) != len(topics):
        return "Har topic ka waqt chahiye"
    if sum(durations) != total_minutes * 60:
        return "Topics ka total waqt video ki duration ke barabar nahi"
    if any(d < min(MIN_TOPIC_SECONDS, total_minutes * 60 // len(topics)) for d in durations):
        return "Kisi topic ka waqt bahut kam hai"
    return None


def build_plan(main_topic, topics, total_minutes, weights=None):
    """Poora plan: har topic ka naam, seconds aur andaaza lafz. Total hamesha barabar."""
    topics = clean_topics(topics)
    if not " ".join(str(main_topic or "").split()):
        raise ValueError("Main topic likhna zaroori hai")
    if not topics:
        raise ValueError("Kam az kam 1 subtopic chahiye")
    secs = allocate(total_minutes * 60, weights or [1] * len(topics))
    return {"main_topic": " ".join(main_topic.split()), "minutes": total_minutes,
            "topics": [{"title": t, "seconds": s, "words": words_for(s)} for t, s in zip(topics, secs)]}