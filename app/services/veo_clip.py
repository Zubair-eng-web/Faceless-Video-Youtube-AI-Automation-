"""Veo (Gemini API) video clip: optional, default band, sirf chune hue scenes, kharche ki hadd.
Settings: VEO_ENABLED, VEO_SCENES (jaise 3,7-9), VEO_MODEL, VEO_MAX_PER_VIDEO, VEO_MAX_USD_PER_VIDEO,
VEO_USD_PER_SECOND (Google ke pricing page se khud check karke likhein)."""
import hashlib
import re
import time
from pathlib import Path

from app.core.config import settings
from app.services.pixabay import SceneClip

VEO_ID_OFFSET = 3_000_000_000
PROVIDER = "Google Veo"
LICENSE = "AI generated"
DEFAULT_MODEL = "veo-3.1-generate-preview"
CLIP_SECONDS = 8.0
POLL_SECONDS = 10
TIMEOUT_SECONDS = 600
MAX_FAILS = 1


class VeoError(RuntimeError):
    pass


def parse_scenes(text) -> set[int]:
    """'3, 7-9' -> {3, 7, 8, 9}. Ghalat hissa nazar-andaz."""
    out: set[int] = set()
    for part in re.split(r"[,\s;]+", str(text or "")):
        if part.isdigit() and int(part) > 0:
            out.add(int(part))
        elif re.fullmatch(r"\d+-\d+", part):
            a, b = (int(x) for x in part.split("-"))
            if 0 < a <= b <= a + 50:
                out.update(range(a, b + 1))
    return out


def build_prompt(scene, title: str) -> str:
    visual = " ".join((getattr(scene, "visual_description", "") or getattr(scene, "search_query", "") or title).split())
    return (f"{visual}. Topic: {title}. Cinematic, realistic footage, smooth slow camera motion, "
            "no dialogue, no speech, no text, no logos, no watermark.")


def generate_video(prompt, out_path, aspect_ratio, client=None, model=None,
                   sleep=time.sleep, now=time.monotonic) -> Path:
    """Veo se ek clip (mp4). Fail ho to VeoError."""
    from google.genai import types
    if client is None:
        from google import genai
        key = settings.gemini_api_key
        if not key:
            raise VeoError("GEMINI_API_KEY nahi mili")
        client = genai.Client(api_key=key)
    model = model or getattr(settings, "veo_model", "") or DEFAULT_MODEL
    operation = client.models.generate_videos(
        model=model, prompt=prompt, config=types.GenerateVideosConfig(aspect_ratio=aspect_ratio))
    began = now()
    while not operation.done:
        if now() - began > TIMEOUT_SECONDS:
            raise VeoError("Veo ne 10 minute mein video nahi di")
        sleep(POLL_SECONDS)
        operation = client.operations.get(operation)
    videos = getattr(getattr(operation, "response", None), "generated_videos", None)
    if not videos:
        raise VeoError("Veo ne video nahi di (paid key, quota ya safety block ho sakta hai)")
    video = videos[0].video
    client.files.download(file=video)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".part.mp4")
    video.save(str(tmp))
    if not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise VeoError("Veo ki download ki hui file khali hai")
    tmp.replace(out)
    return out


def make_scene_clip_fn(cache_dir, client=None, scenes=None, max_clips=None, max_usd=None,
                       usd_per_second=None, width=None, height=None, video_fn=generate_video, log=print):
    """(scene, board) -> SceneClip ya None. Sirf chune hue scenes, hadd aur fail par khud ruk jata hai."""
    scenes = parse_scenes(getattr(settings, "veo_scenes", "")) if scenes is None else set(scenes)
    max_clips = max_clips if max_clips is not None else getattr(settings, "veo_max_per_video", 1)
    max_usd = max_usd if max_usd is not None else getattr(settings, "veo_max_usd_per_video", 6.0)
    usd_per_second = usd_per_second if usd_per_second is not None else getattr(settings, "veo_usd_per_second", 0.75)
    width = width or getattr(settings, "long_video_width", 1920)
    height = height or getattr(settings, "long_video_height", 1080)
    aspect = "9:16" if height > width else "16:9"
    cost = CLIP_SECONDS * float(usd_per_second)
    cache = Path(cache_dir)
    state = {"count": 0, "spent": 0.0, "fails": 0}

    def make(scene, board):
        if scene.number not in scenes or state["fails"] >= MAX_FAILS:
            return None
        prompt = build_prompt(scene, getattr(board, "title", "") or "")
        digest = hashlib.sha1(f"{prompt}|{aspect}".encode("utf-8")).hexdigest()
        path = cache / "clips" / f"veo_{digest[:16]}.mp4"
        if not (path.exists() and path.stat().st_size > 0):
            if state["count"] >= max_clips:
                log(f"Scene {scene.number}: Veo ki hadd ({max_clips} clip) poori, stock use hoga")
                return None
            if state["spent"] + cost > max_usd:
                log(f"Scene {scene.number}: Veo ka kharcha ${state['spent'] + cost:.2f} hadd ${max_usd:.2f} se zyada, stock use hoga")
                return None
            try:
                from app.services.gemini_client import _count_usage
                _count_usage()
                video_fn(prompt, path, aspect, client=client)
            except Exception as exc:  # noqa: BLE001 - Veo fail ho to pipeline nahi rukni chahiye
                state["fails"] += 1
                log(f"Scene {scene.number}: Veo clip nahi bani ({str(exc)[:120]})")
                return None
            state["count"] += 1
            state["spent"] += cost
            log(f"Scene {scene.number}: Veo clip bani (andaza ${cost:.2f}, ab tak ${state['spent']:.2f})")
        return SceneClip(
            scene_number=scene.number, clip_id=VEO_ID_OFFSET + int(digest[:8], 16) % 900_000_000,
            path=str(path), query=prompt[:100], width=width, height=height, duration=CLIP_SECONDS,
            portrait=height > width, page_url="", author="", provider=PROVIDER, license=LICENSE)

    return make
