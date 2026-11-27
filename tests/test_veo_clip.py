from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import long_clips, short_clips, veo_clip
from app.services.pexels import StockCandidate
from app.services.pixabay import PixabayError


def _scene(n):
    return SimpleNamespace(number=n, duration=5.0, search_query=f"q{n}", visual_description=f"black hole {n}")


def _board(n=2):
    return SimpleNamespace(title="Space", scenes=[_scene(i) for i in range(1, n + 1)])


def _fake(calls):
    def fn(prompt, out_path, aspect, client=None):
        calls.append(aspect)
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(b"x")
    return fn


def _make(tmp, calls, **kw):
    kw.setdefault("width", 1920)
    kw.setdefault("height", 1080)
    return veo_clip.make_scene_clip_fn(tmp, video_fn=_fake(calls), log=lambda *_: None, **kw)


def test_parse_scenes():
    assert veo_clip.parse_scenes("3, 7-9 x") == {3, 7, 8, 9}
    assert veo_clip.parse_scenes("") == set() and veo_clip.parse_scenes(None) == set()


def test_only_chosen_scenes_and_landscape(tmp_path):
    calls = []
    make = _make(tmp_path, calls, scenes={2}, max_clips=5, max_usd=100, usd_per_second=1)
    assert make(_scene(1), _board()) is None
    clip = make(_scene(2), _board())
    assert clip.provider == "Google Veo" and clip.portrait is False and calls == ["16:9"]


def test_portrait_aspect(tmp_path):
    calls = []
    clip = _make(tmp_path, calls, scenes={1}, max_clips=5, max_usd=100, usd_per_second=1,
                 width=1080, height=1920)(_scene(1), _board())
    assert calls == ["9:16"] and clip.portrait is True


def test_clip_count_limit(tmp_path):
    calls = []
    make = _make(tmp_path, calls, scenes={1, 2}, max_clips=1, max_usd=100, usd_per_second=1)
    assert make(_scene(1), _board()) is not None
    assert make(_scene(2), _board()) is None and len(calls) == 1


def test_cost_limit(tmp_path):
    calls = []
    make = _make(tmp_path, calls, scenes={1, 2}, max_clips=5, max_usd=10, usd_per_second=0.75)  # 6 dollar har clip
    assert make(_scene(1), _board()) is not None
    assert make(_scene(2), _board()) is None and len(calls) == 1


def test_cache_hit_is_free(tmp_path):
    calls = []
    kw = dict(scenes={1}, max_clips=1, max_usd=100, usd_per_second=1)
    _make(tmp_path, calls, **kw)(_scene(1), _board())
    again = _make(tmp_path, calls, **kw)(_scene(1), _board())
    assert again is not None and len(calls) == 1


def test_failure_stops_further_tries(tmp_path):
    n = []

    def boom(prompt, out_path, aspect, client=None):
        n.append(1)
        raise RuntimeError("no paid key")
    make = veo_clip.make_scene_clip_fn(tmp_path, scenes={1, 2}, max_clips=5, max_usd=100, usd_per_second=1,
                                       width=1920, height=1080, video_fn=boom, log=lambda *_: None)
    assert make(_scene(1), _board()) is None and make(_scene(2), _board()) is None
    assert len(n) == 1


def test_long_clips_uses_veo_before_stock(tmp_path):
    queries = []
    cand = StockCandidate(id=5, page_url="u", tags="t", duration=8.0, url="x", width=1920, height=1080, author="a")

    def search(q, client, **k):
        queries.append(q)
        return [cand]
    veo = _make(tmp_path, [], scenes={1}, max_clips=1, max_usd=100, usd_per_second=1)
    clips, rep = long_clips.collect_long_clips(
        _board(2), None, search_fn=search, download_fn=lambda c, cl, **k: "clip.mp4",
        sleep=lambda s: None, throttle=0, check_fn=lambda p: True, ai_fn=lambda s, b: None, veo_fn=veo)
    assert clips[0].provider == "Google Veo" and clips[1].provider == "Pexels"
    assert "q1" not in queries and rep.ai_scenes == [1]


def test_short_clips_uses_veo_for_chosen_scene(tmp_path):
    queries = []
    cand = StockCandidate(id=6, page_url="u", tags="t", duration=8.0, url="x", width=1080, height=1920, author="a")

    def search(q, client, **k):
        queries.append(q)
        return [cand]
    veo = _make(tmp_path, [], scenes={1}, max_clips=1, max_usd=100, usd_per_second=1, width=1080, height=1920)
    out = short_clips.collect_short_clips(
        _board(2), None, search_fn=search, download_fn=lambda c, cl, **k: "clip.mp4", ai_fn=lambda s, b: None,
        veo_fn=veo, sleep=lambda s: None, progress=lambda *_: None)
    assert out[0].provider == "Google Veo" and out[1].provider == "Pexels" and "q1" not in queries
