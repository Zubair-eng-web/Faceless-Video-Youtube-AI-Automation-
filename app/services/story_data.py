"""Story data aur memory (Task 104): structured story, chapters, scenes, characters, locations,
compact summary aur multi-part continuation. Koi Gemini request nahi; poori story baar baar nahi bheji jati."""
import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

STORY_FILE = "story.json"
_NUM = r"(?:\d+|[ivxlc]+|one|two|three|four|five|six|seven|eight|nine|ten)"
_HEAD = re.compile(rf"^\s*(?:chapter|part|\u0628\u0627\u0628|\u062d\u0635\u06c1)\s+({_NUM})\b\s*[:\-.\u2013]?\s*(.*)$", re.I)


class Character(BaseModel):
    name: str
    role: str = ""
    description: str = ""
    voice: str = ""


class Location(BaseModel):
    name: str
    description: str = ""


class StoryScene(BaseModel):
    number: int
    text: str
    summary: str = ""
    location: str = ""
    characters: list[str] = Field(default_factory=list)


class StoryChapter(BaseModel):
    number: int
    title: str = ""
    summary: str = ""
    scenes: list[StoryScene] = Field(default_factory=list)


class Story(BaseModel):
    title: str
    language: str = "English"
    logline: str = ""
    characters: list[Character] = Field(default_factory=list)
    locations: list[Location] = Field(default_factory=list)
    chapters: list[StoryChapter] = Field(default_factory=list)
    part: int = 1
    parts_total: int = 1


def clip(text: str, max_words: int) -> str:
    w = text.split()
    return " ".join(w) if len(w) <= max_words else " ".join(w[:max_words]) + "..."


def _flush(out, title, buf):
    body = "\n".join(buf).strip()
    if body or title:
        out.append((title or "", body))


def split_chapters(text: str) -> list[tuple[str, str]]:
    """Text ko (title, body) chapters mein todna. Heading na ho to ek hi chapter."""
    text = (text or "").replace("\r\n", "\n")
    out, title, buf = [], None, []
    for line in text.split("\n"):
        if _HEAD.match(line) and len(line.split()) <= 10:
            if title is not None or "".join(buf).strip():
                _flush(out, title, buf)
            title, buf = line.strip(), []
        else:
            buf.append(line)
    _flush(out, title, buf)
    if not out and text.strip():
        return [("", text.strip())]
    return out


def group_scenes(body: str, max_words: int = 60) -> list[str]:
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body) if p.strip()]
    if len(paras) <= 1:
        paras = [" ".join(l.split()) for l in body.split("\n") if l.strip()]
    scenes, cur = [], []
    for p in paras:
        cur.append(p)
        if sum(len(x.split()) for x in cur) >= max_words:
            scenes.append(" ".join(cur))
            cur = []
    if cur:
        scenes.append(" ".join(cur))
    return scenes


def _mentions(text: str, names: list[str]) -> list[str]:
    return [n for n in names if n and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text, re.I)]


def refresh_mentions(story: Story) -> Story:
    """Har scene ke characters aur location dobara pehchanna (location na mile to pichla)."""
    cn = [c.name for c in story.characters]
    ln = [l.name for l in story.locations]
    prev = ""
    for ch in story.chapters:
        for sc in ch.scenes:
            locs = _mentions(sc.text, ln)
            sc.location = locs[0] if locs else prev
            prev = sc.location
            sc.characters = _mentions(sc.text, cn)
    return story


def build_story(title, text, language="English", characters=None, locations=None, max_scene_words=60) -> Story:
    story = Story(title=(title or "").strip() or "Untitled", language=language,
                  characters=list(characters or []), locations=list(locations or []))
    num = 0
    for ci, (ctitle, body) in enumerate(split_chapters(text), start=1):
        scenes = []
        for piece in group_scenes(body, max_scene_words):
            num += 1
            scenes.append(StoryScene(number=num, text=piece, summary=clip(piece, 18)))
        story.chapters.append(StoryChapter(number=ci, title=ctitle or f"Chapter {ci}",
                                           summary=clip(" ".join(body.split()), 30), scenes=scenes))
    return refresh_mentions(story)


def add_character(story: Story, name, role="", description="", voice="") -> Story:
    for c in story.characters:
        if c.name.lower() == name.strip().lower():
            c.role, c.description, c.voice = role or c.role, description or c.description, voice or c.voice
            return refresh_mentions(story)
    story.characters.append(Character(name=name.strip(), role=role, description=description, voice=voice))
    return refresh_mentions(story)


def add_location(story: Story, name, description="") -> Story:
    for l in story.locations:
        if l.name.lower() == name.strip().lower():
            l.description = description or l.description
            return refresh_mentions(story)
    story.locations.append(Location(name=name.strip(), description=description))
    return refresh_mentions(story)


def chapter_of(story: Story, number: int) -> StoryChapter:
    for c in story.chapters:
        if c.number == number:
            return c
    raise ValueError(f"Chapter {number} nahi mila")


def set_summary(story: Story, number: int, summary: str) -> Story:
    chapter_of(story, number).summary = " ".join(summary.split())
    return story


def compact_summary(story: Story, upto: int | None = None, max_words: int = 250) -> str:
    """Chhota summary: title, characters aur chapters ke summary (upto se pehle wale). Budget ke andar."""
    chs = [c for c in story.chapters if upto is None or c.number < upto]
    head = [f"Story: {story.title}"]
    if story.logline:
        head.append(f"Logline: {story.logline}")
    if story.characters:
        head.append("Characters: " + "; ".join(f"{c.name} ({c.role})" if c.role else c.name for c in story.characters))
    head_text = "\n".join(head)
    if not chs:
        return head_text
    budget = max(8, (max_words - len(head_text.split())) // len(chs))
    lines = [f"Ch{c.number} {c.title}: {clip(c.summary, budget)}" for c in chs]
    return head_text + "\n" + "\n".join(lines)


def continuation_context(story: Story, chapter_number: int, tail_words: int = 50, max_words: int = 250) -> dict:
    """Chapter likhne ke liye chhota context: pichla summary, pichle scene ka tail, is chapter ke characters."""
    ch = chapter_of(story, chapter_number)
    prev = [s for c in story.chapters if c.number < chapter_number for s in c.scenes]
    names = []
    for s in ch.scenes:
        for n in s.characters:
            if n not in names:
                names.append(n)
    return {
        "chapter_title": ch.title,
        "summary": compact_summary(story, upto=chapter_number, max_words=max_words),
        "previous_tail": " ".join(prev[-1].text.split()[-tail_words:]) if prev else "",
        "location": prev[-1].location if prev else "",
        "characters": [{"name": c.name, "role": c.role, "description": c.description}
                       for c in story.characters if c.name in names],
    }


def split_parts(story: Story, max_scenes: int = 40) -> list[list[int]]:
    """Lambi story ko parts mein (chapter numbers ki lists). Ek chapter kabhi nahi tootta."""
    parts, cur, count = [], [], 0
    for c in story.chapters:
        n = len(c.scenes)
        if cur and count + n > max_scenes:
            parts.append(cur)
            cur, count = [], 0
        cur.append(c.number)
        count += n
    if cur:
        parts.append(cur)
    return parts


def part_story(story: Story, numbers: list[int], part: int, parts_total: int) -> Story:
    copy = story.model_copy(deep=True)
    copy.chapters = [c for c in copy.chapters if c.number in numbers]
    copy.part, copy.parts_total = part, parts_total
    return copy


def story_stats(story: Story) -> dict:
    scenes = [s for c in story.chapters for s in c.scenes]
    return {"chapters": len(story.chapters), "scenes": len(scenes),
            "words": sum(len(s.text.split()) for s in scenes)}


def save_story(run, story: Story) -> Path:
    run = Path(run)
    run.mkdir(parents=True, exist_ok=True)
    f = run / STORY_FILE
    f.write_text(story.model_dump_json(indent=2), encoding="utf-8")
    return f


def load_story(run) -> Story | None:
    f = Path(run) / STORY_FILE
    try:
        return Story.model_validate_json(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None