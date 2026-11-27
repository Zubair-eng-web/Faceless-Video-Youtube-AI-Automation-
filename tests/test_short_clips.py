from types import SimpleNamespace

import pytest

from app.services import ai_image, short_clips, stock
from app.services.pexels import StockCandidate
from app.services.pixabay import PixabayError, SceneClip


def _board(n=2):
    scenes = [SimpleNamespace(number=i, duration=5.0, search_query=f"topic {i}", visual_description="x",
                              narration="n") for i in range(1, n + 1)]
    return SimpleNamespace(title="Space", scenes=scenes)


def _cand(i, provider_cls=StockCandidate, w=1080, h=1920):
    return provider_cls(id=i, page_url=f"https://x/{i}", tags="space", duration=8.0,
                        url=f"https://x/{i}.mp4", width=w, height=h, author="auth")


def _dl(c, client, cache_dir=None, sleep=None):
    return f"clip_{c.id}.mp4"


def _ai_clip(n):
    return SceneClip(scene_number=n, clip_id=900 + n, path="ai.mp4", query="q", width=1080, height=1920,
                     duration=5.0, portrait=True, page_url="", author="", provider="Gemini AI",
                     license="AI generated")


def test_unique_clip_per_scene_and_provider_recorded():
    cands = [_cand(1), _cand(2)]
    out = short_clips.collect_short_clips(_board(2), None, search_fn=lambda q, c, **k: cands,
                                          download_fn=_dl, ai_fn=None, sleep=lambda s: None)
    assert [c.scene_number for c in out] == [1, 2]
    assert len({c.clip_id for c in out}) == 2
    assert out[0].provider == "Pexels"
    assert out[0].portrait is True


def test_falls_back_to_ai_when_no_stock():
    out = short_clips.collect_short_clips(_board(1), None, search_fn=lambda q, c, **k: [],
                                          download_fn=_dl, ai_fn=lambda s, b: _ai_clip(s.number),
                                          sleep=lambda s: None, progress=lambda *_: None)
    assert out[0].provider == "Gemini AI"


def test_raises_when_nothing_and_no_ai():
    with pytest.raises(PixabayError):
        short_clips.collect_short_clips(_board(1), None, search_fn=lambda q, c, **k: [],
                                        download_fn=_dl, ai_fn=None, sleep=lambda s: None)


def test_search_error_goes_to_ai_not_crash():
    def bad(q, c, **k):
        raise RuntimeError("boom")
    out = short_clips.collect_short_clips(_board(1), None, search_fn=bad, download_fn=_dl,
                                          ai_fn=lambda s, b: _ai_clip(s.number), sleep=lambda s: None,
                                          progress=lambda *_: None)
    assert out[0].clip_id == 901


def test_default_search_asks_portrait(monkeypatch):
    seen = {}

    def fake(query, client, **kw):
        seen.update(kw)
        return []
    monkeypatch.setattr(stock, "search_videos", fake)
    short_clips._default_search("space", None)
    assert seen["orientation"] == "portrait"


def test_ai_prompt_portrait_vs_landscape():
    scene = SimpleNamespace(visual_description="black hole", search_query="", number=1)
    assert "9:16" in ai_image.build_prompt(scene, "T", portrait=True)
    assert "16:9" in ai_image.build_prompt(scene, "T")
