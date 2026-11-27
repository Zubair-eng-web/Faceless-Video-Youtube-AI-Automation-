"""Story-to-Video (Task 105): story.json -> long pipeline ke maujooda stages (fact-check ke baghair, kahani fiction hai).
Gemini ko poori story nahi jati: har chapter ke scenes ke liye 1 request (chhote summary ke saath), sirf visuals ke liye."""
import json
import re
from pathlib import Path
from types import SimpleNamespace as NS

from pydantic import BaseModel, Field

from app.services import long_pipeline as lp
from app.services import story_data as sd
from app.services.long_script import (ChapterInfo, LongConfig, LongScript, Scene, Storyboard, _save,
                                      split_scene, word_count)

CHUNK = 25
SYSTEM_PROMPT = ("You plan visuals for narrated story videos made from stock footage. Give concrete, filmable "
                 "visuals. Never name real people and never ask for on-screen text or graphic violence.")


class StoryError(RuntimeError):
    pass


class SceneVisual(BaseModel):
    number: int
    visual_description: str = ""
    search_query: str = ""


class VisualPlan(BaseModel):
    items: list[SceneVisual] = Field(default_factory=list)


def _select(story, chapters=None):
    return [c for c in story.chapters if chapters is None or c.number in chapters]


def estimate_scenes(story, cfg, chapters=None) -> int:
    return sum(len(split_scene(s.text, cfg.max_scene_words)) for c in _select(story, chapters) for s in c.scenes)


def parts_for(story, cfg) -> list[list[int]]:
    """Chapter numbers ke parts, taake har part max_scenes ke andar rahe."""
    total = sum(len(c.scenes) for c in story.chapters)
    if not total:
        return []
    ratio = max(1.0, estimate_scenes(story, cfg) / total)
    return sd.split_parts(story, max(1, int(cfg.max_scenes // ratio)))


def visuals_prompt(story, chapter, scenes) -> str:
    ctx = sd.continuation_context(story, chapter.number)
    cast = "\n".join(f"- {c['name']}: {c['description'] or c['role'] or 'character'}"
                     for c in ctx["characters"]) or "- (no named characters)"
    listing = "\n".join(f"{s.number}: {sd.clip(s.text, 45)}" for s in scenes)
    return (
        f"Story: {story.title}\nStory so far:\n{ctx['summary']}\n\n"
        f"Chapter {chapter.number}: {chapter.title}\nCharacters in this chapter:\n{cast}\n\n"
        "For EACH numbered scene below give:\n"
        "- number: the scene number\n"
        "- visual_description: what the viewer sees, concrete and filmable, in English\n"
        "- search_query: 2 to 4 ENGLISH words for a stock footage search (concrete nouns, no names), "
        "different for every scene.\n\n" + listing)


def fallback_visual(scene, chapter):
    query = (scene.location or chapter.title or "").strip()
    if not query or not query.isascii():
        query = "nature landscape"
    return sd.clip(scene.text, 12), query


def _load_plan(f):
    try:
        return VisualPlan.model_validate_json(Path(f).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def get_visuals(story, chapter, client, run, progress, warnings) -> dict:
    """{scene number: (visual_description, search_query)}; chapter ke liye file mein cache."""
    f = Path(run) / f"story_visuals_{chapter.number:02d}.json"
    plan = _load_plan(f)
    numbers = [s.number for s in chapter.scenes]
    if plan and all(n in {i.number for i in plan.items} for n in numbers):
        return {i.number: (i.visual_description, i.search_query) for i in plan.items}
    items, failed = {}, False
    for i in range(0, len(chapter.scenes), CHUNK):
        chunk = chapter.scenes[i:i + CHUNK]
        try:
            got = client.generate_json(visuals_prompt(story, chapter, chunk), VisualPlan,
                                       system=SYSTEM_PROMPT, temperature=0.6)
            for it in got.items:
                items[it.number] = it
        except Exception as exc:  # noqa: BLE001
            failed = True
            warnings.append(f"Chapter {chapter.number}: visuals Gemini se nahi bane ({exc}); simple queries use hui")
    out = {}
    for s in chapter.scenes:
        it = items.get(s.number)
        query = " ".join(((it.search_query if it else "") or "").split())
        visual = " ".join(((it.visual_description if it else "") or "").split())
        if not query:
            fv, query = fallback_visual(s, chapter)
            visual = visual or fv
        out[s.number] = (visual or query, query)
    if not failed:
        f.write_text(VisualPlan(items=[SceneVisual(number=n, visual_description=v, search_query=q)
                                       for n, (v, q) in out.items()]).model_dump_json(indent=2), encoding="utf-8")
    return out


def build_story_script(story, client, run_dir, cfg=None, progress=print, chapters=None) -> LongScript:
    cfg = cfg or LongConfig.from_env()
    run = Path(run_dir)
    run.mkdir(parents=True, exist_ok=True)
    wps = cfg.words_per_minute / 60
    warnings, scenes, infos = [], [], []
    chosen = _select(story, chapters)
    for pos, ch in enumerate(chosen, start=1):
        if not ch.scenes:
            continue
        progress(f"Chapter {pos}/{len(chosen)}: visuals ban rahe hain...")
        vis = get_visuals(story, ch, client, run, progress, warnings)
        first, words = len(scenes) + 1, 0
        for sc in ch.scenes:
            visual, query = vis[sc.number]
            for piece in split_scene(sc.text, cfg.max_scene_words):
                n = word_count(piece)
                words += n
                scenes.append(Scene(number=len(scenes) + 1, narration=piece, visual_description=visual,
                                    search_query=query, duration=round(max(n / wps, 1.5), 2)))
        if len(scenes) >= first:
            infos.append(ChapterInfo(title=ch.title, first_scene=first, last_scene=len(scenes), words=words))
    if not scenes:
        raise StoryError("Story mein koi scene nahi bana")
    if len(scenes) > cfg.max_scenes:
        warnings.append(f"{len(scenes)} scenes bane (hadd {cfg.max_scenes}); story ko parts mein banayein")
    total = sum(i.words for i in infos)
    title = story.title + (f" - Part {story.part}" if story.parts_total > 1 else "")
    hook = re.split(r"(?<=[.!?\u0964\u06d4\u061f])\s+", scenes[0].narration)[0]
    board = Storyboard(title=title, hook=hook, language=story.language, scenes=scenes)
    result = LongScript(storyboard=board, chapters=infos, minutes=round(max(total / cfg.words_per_minute, 0.1), 2),
                        words=total, warnings=warnings)
    (run / "storyboard.json").write_text(board.model_dump_json(indent=2), encoding="utf-8")
    _save(run / "long_script.json", result)
    return result


def _params(run) -> dict:
    f = Path(run) / "long_params.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        return {}


def st_story_script(c):
    f = Path(c.run) / "long_script.json"
    if f.is_file():
        c.script = LongScript.model_validate_json(f.read_text(encoding="utf-8"))
        return
    c.script = build_story_script(c.story, c.client, c.run, progress=c.log, chapters=c.chapters)


def story_stages():
    return [("script", st_story_script)] + [s for s in lp.STAGES if s[0] not in ("script", "factcheck")]


def run_story_pipeline(run_dir, client, http, voice=None, transition=0.4, log=print):
    run = Path(run_dir)
    story = sd.load_story(run)
    if story is None:
        raise StoryError("story.json nahi mili")
    params = _params(run)

    def say(m):
        lp.write_progress(run, message=str(m)[-200:])
        log(m)

    c = NS(topic=story.title, language=story.language, minutes=params.get("minutes") or 0, run=run, client=client,
           http=http, voice=voice, style=None, transition=transition, log=say, needs_review=False,
           story=story, chapters=params.get("chapters"))
    lp.run_stages(c, story_stages())
    return lp.to_result(c)


def default_story_runner(run_dir, voice=None, transition=0.4):
    import httpx
    from app.services.long_script import make_client
    with httpx.Client(timeout=60) as http:
        return run_story_pipeline(run_dir, make_client(), http, voice=voice, transition=transition,
                                  log=lambda m: print(m, flush=True))