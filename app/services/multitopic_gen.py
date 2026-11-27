"""Multi-Topic generation: har topic ek chapter, ek connected script, phir maujooda long pipeline ke stages."""
from pathlib import Path
from types import SimpleNamespace as NS

from app.services import long_pipeline as lp
from app.services import multitopic as mt
from app.services import multitopic_state as ms
from app.services.long_script import (ChapterInfo, ChapterPlan, LongConfig, LongScript, Outline, Scene,
                                      SeriesStyle, Storyboard, _save, get_chapter, split_scene, word_count)


def outline_from_state(state) -> Outline:
    o = state["outline"]
    return Outline(title=o["title"], hook=o.get("hook", ""), chapters=[
        ChapterPlan(title=t["title"], summary=t.get("summary", ""), key_points=list(t.get("key_points") or []))
        for t in o["topics"]])


def topic_targets(state, cfg) -> list[int]:
    return [max(40, mt.words_for(t["seconds"], cfg.words_per_minute)) for t in state["topics"]]


def topic_status(run_dir, state) -> list[dict]:
    """Har topic done hai ya pending (uska chapter file bana hai ya nahi)."""
    run = Path(run_dir)
    return [{"title": t["title"], "seconds": t["seconds"],
             "done": (run / f"long_chapter_{i + 1:02d}.json").is_file()} for i, t in enumerate(state["topics"])]


def generate_multi_script(state, client, run_dir, cfg=None, progress=print, researcher=None) -> LongScript:
    cfg = cfg or LongConfig.from_env()
    outline = outline_from_state(state)
    language = state.get("language") or "English"
    topic = state["main_topic"]
    run = Path(run_dir)
    run.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []
    style = SeriesStyle()
    research = researcher(outline) if researcher else None
    targets = topic_targets(state, cfg)
    wps = cfg.words_per_minute / 60

    scenes: list = []
    infos: list = []
    prev_tail = ""
    for idx, target in enumerate(targets):
        draft = get_chapter(topic, client, language, style, outline, idx, target, cfg, run, prev_tail,
                            progress, warnings, facts=research.facts_for(idx) if research else None)
        first = len(scenes) + 1
        ch_words = 0
        for sd in draft.scenes:
            query = " ".join((sd.search_query or "").split()) or outline.chapters[idx].title
            visual = " ".join((sd.visual_description or "").split()) or query
            for piece in split_scene(sd.narration, cfg.max_scene_words):
                n = word_count(piece)
                ch_words += n
                scenes.append(Scene(number=len(scenes) + 1, narration=piece, visual_description=visual,
                                    search_query=query, duration=round(max(n / wps, 1.5), 2)))
        infos.append(ChapterInfo(title=outline.chapters[idx].title, first_scene=first,
                                 last_scene=len(scenes), words=ch_words))
        prev_tail = " ".join(scenes[-1].narration.split()[-30:])

    if len(scenes) > cfg.max_scenes:
        warnings.append(f"{len(scenes)} scenes bane (hadd {cfg.max_scenes})")
    board = Storyboard(title=outline.title, hook=outline.hook, language=language, scenes=scenes)
    result = LongScript(storyboard=board, chapters=infos, minutes=float(state["minutes"]),
                        words=sum(i.words for i in infos), warnings=warnings)
    (run / "storyboard.json").write_text(board.model_dump_json(indent=2), encoding="utf-8")
    _save(run / "long_script.json", result)
    return result


def st_multi_script(c):
    f = Path(c.run) / "long_script.json"
    if f.is_file():
        c.script = LongScript.model_validate_json(f.read_text(encoding="utf-8"))
        return
    from app.services.long_research import research_long
    c.script = generate_multi_script(
        c.state, c.client, c.run, progress=c.log,
        researcher=lambda o: research_long(c.topic, o, c.client, language=c.language, run_dir=c.run, progress=c.log))


def multi_stages():
    return [("script", st_multi_script)] + [s for s in lp.STAGES if s[0] != "script"]


def run_multi_pipeline(run_dir, client, http, voice=None, transition=0.4, log=print):
    state = ms.require_approved(run_dir)  # approve ke baghair kuch nahi chalta
    run = Path(run_dir)

    def say(m):
        lp.write_progress(run, message=str(m)[-200:])
        log(m)

    c = NS(topic=state["main_topic"], language=state.get("language") or "English", minutes=state["minutes"],
           run=run, client=client, http=http, voice=voice, style=None, transition=transition, log=say,
           needs_review=False, state=state)
    lp.run_stages(c, multi_stages())
    return lp.to_result(c)


def default_multi_runner(run_dir, voice=None, transition=0.4):
    import httpx
    from app.services.long_script import make_client
    with httpx.Client(timeout=60) as http:
        return run_multi_pipeline(run_dir, make_client(), http, voice=voice, transition=transition,
                                  log=lambda m: print(m, flush=True))