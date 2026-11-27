from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import ai_image
from app.services.ai_image import AIImageError, generate_image, kenburns_args, make_scene_clip_fn
from app.services.long_clips import collect_long_clips
from app.services.long_visuals import CreditEntry, credits_text
from app.services.pixabay import SceneClip


class _Part:
    def __init__(self, data=None):
        self.inline_data = SimpleNamespace(data=data) if data else None


def _client(parts):
    resp = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=parts))])
    return SimpleNamespace(models=SimpleNamespace(generate_content=lambda **k: resp))


def _scene(n, text="a black hole"):
    return SimpleNamespace(number=n, duration=5.0, search_query=text, visual_description=f"{text} {n}")


def _video(img, out, seconds, w, h, fps, zoom_in=True):
    Path(out).write_bytes(b"mp4")


def test_generate_image_returns_bytes():
    assert generate_image("p", client=_client([_Part(None), _Part(b"IMG")]), model="m") == b"IMG"


def test_generate_image_without_image_raises():
    with pytest.raises(AIImageError):
        generate_image("p", client=_client([_Part(None)]), model="m")


def test_kenburns_zoom_in_and_out():
    zin = " ".join(kenburns_args("a.png", "o.mp4", 5.0, 1920, 1080, 30, zoom_in=True))
    zout = " ".join(kenburns_args("a.png", "o.mp4", 5.0, 1920, 1080, 30, zoom_in=False))
    assert "zoompan" in zin and "d=150" in zin and "s=1920x1080" in zin
    assert "1+0.25*on/150" in zin
    assert "1.25-0.25*on/150" in zout


def test_scene_clip_built(tmp_path):
    fn = make_scene_clip_fn(tmp_path, image_fn=lambda p, **k: b"\x89PNGdata", video_fn=_video, width=1920, height=1080, fps=30)
    clip = fn(_scene(1), SimpleNamespace(title="T"))
    assert clip.provider == "Gemini AI" and clip.license == "AI generated"
    assert clip.clip_id >= ai_image.AI_ID_OFFSET
    assert Path(clip.path).exists() and clip.duration >= 4.0


def test_max_images_cap(tmp_path):
    fn = make_scene_clip_fn(tmp_path, max_images=2, image_fn=lambda p, **k: b"\x89PNGdata", video_fn=_video,
                            width=1920, height=1080, fps=30)
    board = SimpleNamespace(title="T")
    assert fn(_scene(1, "one"), board) is not None
    assert fn(_scene(2, "two"), board) is not None
    assert fn(_scene(3, "three"), board) is None


def test_stops_after_repeated_failures(tmp_path):
    calls = []

    def bad(prompt, **k):
        calls.append(1)
        raise RuntimeError("quota")

    fn = make_scene_clip_fn(tmp_path, max_images=10, image_fn=bad, video_fn=_video, width=1920, height=1080,
                            fps=30, log=lambda m: None)
    board = SimpleNamespace(title="T")
    assert fn(_scene(1, "a"), board) is None
    assert fn(_scene(2, "b"), board) is None
    assert fn(_scene(3, "c"), board) is None
    assert len(calls) == 2


def test_collect_long_clips_uses_ai_when_no_stock(tmp_path):
    board = SimpleNamespace(title="T", scenes=[_scene(1)])

    def ai(scene, b):
        return SceneClip(scene_number=scene.number, clip_id=ai_image.AI_ID_OFFSET + 1, path=str(tmp_path / "x.mp4"),
                         query="q", width=1920, height=1080, duration=6.0, portrait=False, page_url="",
                         provider="Gemini AI", license="AI generated")

    clips, report = collect_long_clips(
        board, None, search_fn=lambda q, c, **kw: [], download_fn=lambda *a, **k: None,
        sleep=lambda s: None, throttle=0, check_fn=lambda p: True, progress=lambda m: None, ai_fn=ai)
    assert clips[0].provider == "Gemini AI"
    assert report.ai_scenes == [1]
    assert any("AI image" in w for w in report.warnings)


def test_credits_mention_ai():
    e1 = CreditEntry(clip_id=1, provider="Pixabay", license="Pixabay License", author="Sam", page_url="u", scenes=[1])
    e2 = CreditEntry(clip_id=2, provider="Gemini AI", license="AI generated", author="", page_url="", scenes=[2])
    t = credits_text([e1, e2])
    assert "Pixabay (https://pixabay.com)" in t and "AI-generated" in t and "Gemini AI License" not in t
    assert credits_text([e2]) == "Some visuals are AI-generated (Gemini)."
