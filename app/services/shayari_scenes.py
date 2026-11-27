"""Cinematic scene planner (Task 90): har sher ka alag, chehre ke baghair scene.

Imagery Task 87 ke tajziye se aati hai (koi extra Gemini request nahi). Clips ke liye purana
collect_short_clips reuse hota hai; AI_IMAGE_FALLBACK=true ho to AI image pehle try hoti hai.
"""
import hashlib
import random
import re
import time
from pathlib import Path

from app.core.config import settings
from app.core.models import Scene, Storyboard
from app.services import ai_image, short_clips, stock
from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_ledger as ledger
from app.services import shayari_text as text_mod

SCENES_FILE = "shayari_scenes.json"
VISUAL_MODES = ("auto", "stock", "ai_first")
STOP_WORDS = frozenset("a an the of at on in under with by over to and for from into its his her their through".split())

SHOTS = (
    "wide establishing shot", "slow close-up detail shot", "silhouette against the light", "low-angle shot",
    "soft-focus macro shot", "top-down view", "medium shot with shallow focus",
    "view from behind with no face visible",
)
EMOTION_VISUALS = {
    "sad": {
        "motifs": ["rain streaking a window at dusk", "an empty wooden bench under a streetlamp",
                   "a lone candle burning low", "fallen leaves drifting on wet stone",
                   "a quiet harbour at twilight", "an unlit lantern swaying in the wind"],
        "palettes": ["muted blue-grey palette", "desaturated teal and slate tones",
                     "cold twilight blues with a single warm accent"],
        "lights": ["soft overcast light", "dim lamp glow", "blue hour light"]},
    "heartbreak": {
        "motifs": ["a cracked teacup on a windowsill", "two empty chairs facing each other",
                   "a torn paper boat on dark water", "wilted roses scattered on a table",
                   "a stopped clock in an empty room", "a long shadow on a deserted road"],
        "palettes": ["bruised purple and grey palette", "faded red against cold grey",
                     "deep indigo with ember highlights"],
        "lights": ["low window light", "fading dusk light", "single hanging bulb glow"]},
    "romantic": {
        "motifs": ["moonlight over a calm lake", "two cups of tea steaming by a window",
                   "rose petals on an old letter", "fireflies in a warm garden at dusk",
                   "a candlelit table with soft bokeh", "a quiet rooftop under string lights"],
        "palettes": ["warm rose and amber palette", "soft peach and deep teal", "golden and dusky pink tones"],
        "lights": ["candlelight", "golden hour light", "soft moonlight"]},
    "motivational": {
        "motifs": ["sunrise breaking over a mountain ridge", "a winding road climbing a hill at dawn",
                   "a lone tree standing strong in open fields", "waves crashing on a rocky shore",
                   "a stone staircase leading toward the light", "clouds parting over a valley"],
        "palettes": ["bold gold and deep blue palette", "fresh green and bright sky tones",
                     "warm orange against cool shadows"],
        "lights": ["bright sunrise light", "hard morning sun", "breaking clouds with sun rays"]},
    "spiritual": {
        "motifs": ["soft light through a carved lattice window", "a still desert dune at first light",
                   "a floating oil lamp on a river", "a dome silhouette against a glowing sky",
                   "clouds moving over a quiet courtyard", "tall pillars in golden haze"],
        "palettes": ["gold and deep emerald palette", "soft white and warm sand tones",
                     "twilight violet with golden light"],
        "lights": ["diffused golden light", "pre-dawn glow", "light rays through haze"]},
    "nostalgic": {
        "motifs": ["an old film camera on a wooden desk", "faded photographs scattered on a table",
                   "a vintage bicycle against a sunlit wall", "an empty swing in golden afternoon light",
                   "a dusty window with warm light", "a train platform at amber sunset"],
        "palettes": ["faded sepia and warm amber palette", "washed-out teal and cream tones",
                     "vintage film colours with soft grain"],
        "lights": ["amber afternoon light", "warm window light", "sunset glow"]},
    "joyful": {
        "motifs": ["kites rising into a bright sky", "sunlit fields of yellow flowers",
                   "footprints on a sandy beach", "colourful lanterns glowing at a festival",
                   "spinning leaves in golden light", "rain puddles reflecting a blue sky"],
        "palettes": ["bright saturated palette", "sunny yellow and sky blue tones", "fresh multicolour pastel palette"],
        "lights": ["bright midday sun", "warm afternoon light", "sparkling backlight"]},
    "philosophical": {
        "motifs": ["an hourglass on a stone ledge", "ripples spreading across still water",
                   "a path splitting in a misty forest", "a vast starry sky above a silent desert",
                   "an open book with turning pages", "a spiral staircase seen from above"],
        "palettes": ["monochrome with a hint of blue", "muted earth tones and shadow", "deep navy and silver palette"],
        "lights": ["soft diffused light", "misty morning light", "starlight"]},
    "patriotic": {
        "motifs": ["mountains at sunrise over a sweeping valley", "a wide river winding through green fields",
                   "an ancient fort wall at golden hour", "farmland rows under a wide sky",
                   "a bird of prey soaring over cliffs", "a long road across open plains"],
        "palettes": ["rich earth and green palette", "golden hour warm tones", "deep green and sky blue"],
        "lights": ["golden hour light", "clear morning light", "late afternoon sun"]},
    "neutral": {
        "motifs": ["slow clouds over rolling hills", "soft light moving across a quiet room",
                   "a calm river in morning mist", "leaves rustling in a gentle wind",
                   "a quiet street after rain", "dust motes in a sunbeam"],
        "palettes": ["natural soft palette", "gentle earth tones", "calm muted colours"],
        "lights": ["soft daylight", "gentle window light", "diffused morning light"]},
}


def _seed(poem, emotion, salt="") -> int:
    digest = hashlib.sha256(("%s|%s|%s|scenes" % (poem.get("text", ""), emotion, salt)).encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def _clean_phrase(value, limit=80) -> str:
    return " ".join(str(value or "").split())[:limit]


def _capital(s) -> str:
    return s[:1].upper() + s[1:]


def _pick_motif(motifs, used, rng) -> str:
    pool = [m for m in motifs if m not in used] or list(motifs)
    m = rng.choice(pool)
    used.add(m)
    return m


def _pick_shot(prev, rng) -> str:
    return rng.choice([s for s in SHOTS if s != prev])


def _query(imagery, motif, emotion) -> str:
    for phrase in list(imagery) + [motif]:
        words = [w for w in re.findall(r"[a-z]+", str(phrase).lower()) if w not in STOP_WORDS]
        if words:
            if len(words) < 2:
                words.append(emotion if emotion != "neutral" else "cinematic")
            return " ".join(words[:4])
    return "%s cinematic" % emotion


def plan(poem, analysis, voiceover=None, seed=None, salt="") -> dict:
    """{'board': Storyboard, 'details': [...], 'style': {...}, 'seed': int}."""
    poem = text_mod.assert_ready(poem)
    overall = emo.normalize_emotion((analysis or {}).get("overall_emotion"))
    used_seed = int(seed) if seed is not None else _seed(poem, overall, salt)
    rng = random.Random(used_seed)
    base_vis = EMOTION_VISUALS.get(overall, EMOTION_VISUALS["neutral"])
    palette = rng.choice(base_vis["palettes"])
    dur_by = {s.number: s.duration for s in voiceover.scenes} if voiceover is not None else {}
    prev_shot, used_motifs = None, set()
    scenes, details = [], []
    for unit in poem["units"]:
        idx = int(unit["index"])
        info = emo.unit_info(analysis, idx)
        emotion = emo.normalize_emotion(info.get("emotion"))
        vis = EMOTION_VISUALS.get(emotion, base_vis)
        imagery = [_clean_phrase(x) for x in (info.get("imagery") or []) if str(x).strip()][:3]
        motif = _pick_motif(vis["motifs"], used_motifs, rng)
        subject = ", ".join(imagery) if imagery else motif
        shot = _pick_shot(prev_shot, rng)
        prev_shot = shot
        light = rng.choice(vis["lights"])
        meaning = _clean_phrase(info.get("meaning"), 140)
        parts = ["%s of %s." % (_capital(shot), subject), "%s, %s." % (palette, light), "Mood: %s." % emotion]
        if meaning:
            parts.append("Evokes: %s." % meaning.rstrip("."))
        parts.append("35mm film look, shallow depth of field, no visible faces, no text.")
        query = _query(imagery, motif, emotion)
        duration = float(dur_by.get(idx) or max(3.0, round(unit["word_count"] / text_mod.WORDS_PER_SECOND
                                                            + text_mod.PAUSE_PER_UNIT, 2)))
        scenes.append(Scene(number=idx, narration=unit["text"].replace("\n", " "),
                            visual_description=" ".join(parts), search_query=query, duration=duration))
        details.append({"scene": idx, "shot": shot, "subject": subject, "light": light, "emotion": emotion,
                        "query": query, "duration": duration})
    first_line = poem["units"][0]["lines"][0]
    title = (poem.get("title") or "").strip() or first_line[:60]
    board = Storyboard(title=title, hook=first_line, language=poem["language"], scenes=scenes)
    return {"board": board, "details": details, "style": {"palette": palette, "emotion": overall},
            "seed": used_seed}


def plan_scenes(poem, analysis, voiceover=None, seed=None, salt="") -> Storyboard:
    return plan(poem, analysis, voiceover, seed, salt)["board"]


def save_plan(run_dir, result):
    """storyboard.json (purane pipeline jaisa) aur shayari_scenes.json (style ka record)."""
    run = Path(run_dir)
    run.mkdir(parents=True, exist_ok=True)
    (run / "storyboard.json").write_text(result["board"].model_dump_json(indent=2), encoding="utf-8")
    return core.write_json(run / SCENES_FILE, {"seed": result["seed"], "style": result["style"],
                                               "scenes": result["details"]})


def resolve_visual_mode(mode=None) -> str:
    m = (mode or "auto").strip().lower()
    if m not in VISUAL_MODES:
        raise ValueError("visual_mode galat hai. Maujood: " + ", ".join(VISUAL_MODES))
    if m == "auto":
        return "ai_first" if getattr(settings, "ai_image_fallback", False) else "stock"
    return m


def used_clip_ids(db_path=None, runs_root=None, exclude_run=None, max_runs=300) -> set:
    """Pichli videos ki clips ke ids (ledger aur output/runs/*/clips.json se)."""
    ids = set()
    skip = str(Path(exclude_run).resolve()) if exclude_run else None
    if db_path:
        for a in ledger.list_assets(db_path):
            if a["asset_type"] not in ("clip", "image"):
                continue
            if skip and a.get("run_dir") and str(Path(a["run_dir"]).resolve()) == skip:
                continue
            tail = str(a["name"]).rsplit(":", 1)[-1]
            if tail.isdigit():
                ids.add(int(tail))
    root = Path(runs_root) if runs_root else Path(settings.output_dir) / "runs"
    if root.is_dir():
        dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.name, reverse=True)[:max_runs]
        for d in dirs:
            if skip and str(d.resolve()) == skip:
                continue
            data = core.read_json(d / "clips.json")
            if isinstance(data, list):
                for c in data:
                    try:
                        ids.add(int(c["clip_id"]))
                    except (KeyError, TypeError, ValueError):
                        continue
    return ids


def record_clips(db_path, clips, run_dir=None, video_id=None) -> None:
    for c in clips:
        kind = "image" if c.provider == ai_image.PROVIDER else "clip"
        ledger.record_asset(
            db_path, kind, "%s:%s" % (c.provider, c.clip_id), c.page_url or c.provider, c.license or "",
            video_id=video_id, run_dir=run_dir, model=getattr(settings, "ai_image_model", "") if kind == "image" else "",
            prompt=c.query, path=c.path, notes="scene=%s; author=%s" % (c.scene_number, c.author))


def collect_poem_clips(board, http, *, run_dir=None, db_path=None, video_id=None, visual_mode=None,
                       avoid_ids=None, search_fn=None, download_fn=None, ai_fn=None, progress=print):
    """Har scene ki clip. Purani videos ki clips (avoid_ids) nahi lagti. Records clips.json aur ledger."""
    mode = resolve_visual_mode(visual_mode)
    avoid = set(avoid_ids or ())
    base_search = search_fn

    def search(q, client, api_key=None, cache_dir=None, sleep=time.sleep):
        if base_search is not None:
            found = base_search(q, client, api_key=api_key, cache_dir=cache_dir, sleep=sleep)
        else:
            found = stock.search_videos(q, client, api_key=api_key, cache_dir=cache_dir, sleep=sleep,
                                        orientation="portrait")
        return [c for c in found if c.id not in avoid]

    def say(msg):
        progress(str(msg).replace("Veo clip", "AI image clip"))

    veo_fn = None
    if mode == "ai_first":
        veo_fn = ai_fn or ai_image.make_scene_clip_fn(
            settings.cache_dir, max_images=len(board.scenes), width=settings.video_width,
            height=settings.video_height, log=say)
    clips = short_clips.collect_short_clips(board, http, search_fn=search, download_fn=download_fn,
                                            progress=say, veo_fn=veo_fn)
    if run_dir:
        run = Path(run_dir)
        run.mkdir(parents=True, exist_ok=True)
        (run / "clips.json").write_text("[" + ",".join(c.model_dump_json() for c in clips) + "]", encoding="utf-8")
    if db_path:
        record_clips(db_path, clips, run_dir=run_dir, video_id=video_id)
    return clips
