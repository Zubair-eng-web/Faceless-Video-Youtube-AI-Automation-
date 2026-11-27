from pathlib import Path

from app.agents.seo_agent import SEODraft
from app.services import shayari_seo as seo

POEM = {"language": "English", "title": "",
        "units": [{"index": 1, "lines": ["The night is long and quiet", "my heart is slow"], "text": "x", "word_count": 10}],
        "rights": {"type": "original", "poet": "Test Poet", "confirmed_original": True}}
ANALYSIS = {"overall_emotion": "sad", "theme": "night"}


class Good:
    def generate_json(self, prompt, model, system=None, **kw):
        return SEODraft(title="Quiet Night Poem", description="A poem about night.", hashtags=["poetry", "night"],
                        tags=["poetry", "night"], thumbnail_text="Quiet Night")


class Bad:
    def generate_json(self, *a, **k):
        raise RuntimeError("down")


def test_seo_has_credit_and_disclosure():
    pack = seo.generate_shayari_seo(POEM, ANALYSIS, Good())
    assert pack.title == "Quiet Night Poem"
    assert pack.hashtags[0] == "#Shorts"
    assert "Test Poet" in pack.description and "AI-generated" in pack.description


def test_seo_fallback_when_gemini_fails():
    pack = seo.generate_shayari_seo(POEM, ANALYSIS, Bad())
    assert pack.title.startswith("The night")
    assert pack.tags


def test_thumbnail_uses_seo_text(tmp_path):
    seen = {}

    def frame(video, at, out):
        Path(out).write_bytes(b"f")
        return Path(out)

    def thumb(f, text, out, font_path=None, size=None):
        seen["text"] = text
        Path(out).write_bytes(b"t")
        return Path(out)

    pack = seo.generate_shayari_seo(POEM, ANALYSIS, Good())
    out = seo.make_shayari_thumbnail(tmp_path, pack, frame_fn=frame, thumb_fn=thumb)
    assert out.exists() and seen["text"] == "Quiet Night"