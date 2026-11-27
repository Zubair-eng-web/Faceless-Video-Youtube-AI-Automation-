"""AI image (Gemini) + Ken Burns zoom/pan: jin scenes ki stock clip na mile unke liye fallback."""
import hashlib
import subprocess
from pathlib import Path

from app.core.config import settings
from app.services.pixabay import SceneClip

AI_ID_OFFSET = 2_000_000_000
PROVIDER = "Gemini AI"
LICENSE = "AI generated"
DEFAULT_MODEL = "gemini-2.5-flash-image"
MAX_FAILS = 2


class AIImageError(RuntimeError):
    pass


def build_prompt(scene, title: str, portrait: bool = False) -> str:
    visual = " ".join((getattr(scene, "visual_description", "") or getattr(scene, "search_query", "") or title).split())
    shape = "tall 9:16 vertical portrait composition" if portrait else "wide 16:9 landscape composition"
    return (f"{visual}. Topic: {title}. Cinematic, realistic, high detail, {shape}, "
            "no text, no letters, no logos, no watermark.")


def _ext(data: bytes) -> str:
    return ".jpg" if data[:2] == b"\xff\xd8" else ".png"


def generate_image(prompt, client=None, model=None) -> bytes:
    """Gemini image model se ek image (bytes). Fail ho to AIImageError."""
    from google.genai import types
    if client is None:
        from google import genai
        key = settings.gemini_api_key
        if not key:
            raise AIImageError("GEMINI_API_KEY nahi mili")
        client = genai.Client(api_key=key)
    model = model or getattr(settings, "ai_image_model", "") or DEFAULT_MODEL
    response = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
    )
    for cand in getattr(response, "candidates", None) or []:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            data = getattr(inline, "data", None) if inline else None
            mime = str(getattr(inline, "mime_type", "image/") or "image/") if inline else ""
            if data and mime.startswith("image/"):
                return data
    raise AIImageError("Gemini ne image nahi di (free quota ya safety block ho sakta hai)")


def kenburns_args(image_path, out_path, seconds: float, width: int, height: int, fps: int, zoom_in: bool = True) -> list[str]:
    frames = max(int(seconds * fps), 1)
    z = f"1+0.25*on/{frames}" if zoom_in else f"1.25-0.25*on/{frames}"
    vf = (f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,crop={width * 2}:{height * 2},"
          f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps},"
          "setsar=1,format=yuv420p")
    return ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(image_path), "-vf", vf,
            "-t", f"{seconds:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(out_path)]


def make_kenburns(image_path, out_path, seconds, width, height, fps, zoom_in=True, runner=subprocess.run) -> None:
    out = Path(out_path)
    tmp = out.with_name(out.stem + ".part.mp4")
    result = runner(kenburns_args(image_path, tmp, seconds, width, height, fps, zoom_in),
                    capture_output=True, text=True)
    if result.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise AIImageError(f"Ken Burns ffmpeg fail: {result.stderr.strip()[-300:]}")
    tmp.replace(out)


def make_scene_clip_fn(cache_dir, client=None, max_images: int = 6, image_fn=generate_image,
                       video_fn=make_kenburns, width=None, height=None, fps=None, log=print):
    """Ek function (scene, board) -> SceneClip ya None. Hadd aur lagatar fail par khud ruk jata hai."""
    width = width or getattr(settings, "long_video_width", 1920)
    height = height or getattr(settings, "long_video_height", 1080)
    fps = fps or getattr(settings, "video_fps", 30)
    cache = Path(cache_dir)
    state = {"tries": 0, "fails": 0}

    def make(scene, board):
        if state["tries"] >= max_images or state["fails"] >= MAX_FAILS:
            return None
        prompt = build_prompt(scene, getattr(board, "title", "") or "", portrait=height > width)
        digest = hashlib.sha1(prompt.encode("utf-8")).hexdigest()
        seconds = max(float(scene.duration) + 1.5, 4.0)
        video_path = cache / "clips" / f"ai_{digest[:16]}.mp4"
        try:
            if not (video_path.exists() and video_path.stat().st_size > 0):
                state["tries"] += 1
                from app.services.gemini_client import _count_usage
                _count_usage()
                img_dir = cache / "ai_images"
                img_dir.mkdir(parents=True, exist_ok=True)
                image = next(iter(img_dir.glob(f"{digest[:16]}.*")), None)
                if image is None:
                    data = image_fn(prompt, client=client)
                    image = img_dir / f"{digest[:16]}{_ext(data)}"
                    image.write_bytes(data)
                video_path.parent.mkdir(parents=True, exist_ok=True)
                video_fn(image, video_path, seconds, width, height, fps, zoom_in=(scene.number % 2 == 1))
            state["fails"] = 0
        except Exception as exc:  # noqa: BLE001 - AI fallback se pipeline kabhi nahi rukni chahiye
            state["fails"] += 1
            log(f"Scene {scene.number}: AI image nahi bani ({str(exc)[:120]})")
            return None
        return SceneClip(
            scene_number=scene.number, clip_id=AI_ID_OFFSET + int(digest[:8], 16) % 900_000_000,
            path=str(video_path), query=prompt[:100], width=width, height=height,
            duration=round(seconds, 2), portrait=height > width, page_url="", author="",
            provider=PROVIDER, license=LICENSE,
        )

    return make
