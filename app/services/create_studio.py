"""Create Studio: AI image, content text, custom thumbnail. Purane ai_image/thumbnail modules reuse hote hain."""
import re
import time
from pathlib import Path

from pydantic import BaseModel

KINDS = {
    "description": "a YouTube video description (3-5 short paragraphs, then 5-8 hashtags)",
    "post": "a short social media post (under 280 characters, 1-2 hashtags)",
    "script": "a short video script of 6-8 scenes; one narration sentence per scene, numbered",
}
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]{3,80}$")
NON_LATIN = re.compile("[\u0600-\u06FF\u0900-\u097F]")


class ContentOut(BaseModel):
    text: str


def out_dir(base=None) -> Path:
    from app.core.config import settings
    d = Path(base) if base else Path(settings.output_dir) / "create"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ext(data: bytes) -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:2] == b"\xff\xd8":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ".png"


def _stamp() -> str:
    return time.strftime("%Y%m%d_%H%M%S") + "_" + str(time.time_ns())[-5:]


def safe_file(name, base=None):
    if not name or not SAFE_NAME.match(name):
        return None
    f = out_dir(base) / name
    return f if f.is_file() else None


def make_image(prompt, base=None, image_fn=None) -> dict:
    prompt = " ".join((prompt or "").split())
    if len(prompt) < 3:
        raise ValueError("Prompt kam az kam 3 harf ka likhein")
    if image_fn is None:
        from app.services.ai_image import generate_image as image_fn
    data = image_fn(prompt[:500])
    if not data:
        raise RuntimeError("Image nahi bani")
    f = out_dir(base) / ("img_" + _stamp() + _ext(data))
    f.write_bytes(data)
    return {"name": f.name, "size_kb": round(len(data) / 1024), "license": "AI generated (Gemini)"}


def make_content(kind, topic, language, client) -> dict:
    if kind not in KINDS:
        raise ValueError("kind chunein: " + ", ".join(KINDS))
    topic = " ".join((topic or "").split())
    if len(topic) < 3:
        raise ValueError("Topic kam az kam 3 harf ka likhein")
    prompt = (f"Write {KINDS[kind]} in {language or 'English'} about: {topic}. "
              "Do not invent statistics, quotes or claims. Return only the text.")
    res = client.generate_json(prompt, ContentOut, system="You are a careful YouTube content writer.",
                               temperature=0.7)
    return {"kind": kind, "text": res.text.strip()}


def make_custom_thumbnail(video_path, text, base=None, at=2.0, wide=True, fonts_dir=None) -> dict:
    from app.core.config import settings
    from app.services import thumbnail as th
    text = " ".join((text or "").split())
    if not text or len(text.split()) > 8:
        raise ValueError("Thumbnail text 1 se 8 lafz ka hona chahiye")
    if not video_path or not Path(video_path).is_file():
        raise FileNotFoundError("Video file nahi mili")
    size = (1280, 720) if wide else (1080, 1920)
    d = out_dir(base)
    stamp = _stamp()
    frame, out = d / ("frame_" + stamp + ".jpg"), d / ("thumb_" + stamp + ".jpg")
    th.extract_frame(video_path, float(at), frame)
    try:
        used = "simple"
        if NON_LATIN.search(text):
            try:
                from app.services.thumbnail_ass import render_complex_thumbnail
                render_complex_thumbnail(frame, text, out, fonts_dir or settings.fonts_dir, size=size)
                used = "libass (Urdu/Hindi/Arabic)"
            except Exception:  # noqa: BLE001
                th.make_thumbnail(frame, text, out, size=size)
                used = "simple (complex text render fail hua, shaping theek na ho sakti hai)"
        else:
            th.make_thumbnail(frame, text, out, size=size)
    finally:
        frame.unlink(missing_ok=True)
    return {"name": out.name, "size": list(size), "method": used,
            "size_kb": round(out.stat().st_size / 1024)}