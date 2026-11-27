from types import SimpleNamespace

import pytest

from app.services import pexels, stock
from app.services.long_clips import collect_long_clips
from app.services.pexels import PexelsError, StockCandidate, parse_video
from app.services.pixabay import ClipCandidate, PixabayError


@pytest.fixture(autouse=True)
def _reset():
    pexels.reset_limits()
    yield
    pexels.reset_limits()


def _video(vid=123, files=None):
    if files is None:
        files = [
            {"file_type": "video/mp4", "width": 1280, "height": 720, "link": "http://x/hd720.mp4"},
            {"file_type": "video/mp4", "width": 1920, "height": 1080, "link": "http://x/hd1080.mp4"},
            {"file_type": "video/mp4", "width": 3840, "height": 2160, "link": "http://x/4k.mp4"},
            {"file_type": "video/webm", "width": 1920, "height": 1080, "link": "http://x/w.webm"},
        ]
    return {"id": vid, "url": f"https://www.pexels.com/video/black-hole-animation-{vid}/",
            "duration": 12, "user": {"name": "Ali"}, "video_files": files}


class _Resp:
    def __init__(self, status=200, data=None):
        self.status_code = status
        self._data = data or {}
        self.text = ""

    def json(self):
        return self._data


class _Client:
    def __init__(self, *resps):
        self.resps = list(resps)
        self.calls = []

    def get(self, url, params=None, headers=None):
        self.calls.append((url, params, headers))
        return self.resps.pop(0)


def _pix(i):
    return ClipCandidate(id=i, page_url="", tags="", duration=5.0, url="u", width=1920, height=1080)


def _pex(i):
    return StockCandidate(id=pexels.ID_OFFSET + i, page_url="", tags="", duration=5.0, url="u", width=1920, height=1080)


def test_parse_video_picks_smallest_1080_mp4():
    c = parse_video(_video(123))
    assert c.url == "http://x/hd1080.mp4"
    assert c.id == pexels.ID_OFFSET + 123
    assert c.provider == "Pexels" and c.license == "Pexels License"
    assert c.author == "Ali"
    assert c.tags == "black hole animation"


def test_parse_video_small_only_takes_largest():
    files = [{"file_type": "video/mp4", "width": 640, "height": 360, "link": "http://x/a.mp4"},
             {"file_type": "video/mp4", "width": 1280, "height": 720, "link": "http://x/b.mp4"}]
    assert parse_video(_video(1, files)).url == "http://x/b.mp4"


def test_parse_video_without_files_is_none():
    assert parse_video(_video(1, [])) is None
    assert parse_video({"no_id": 1}) is None


def test_search_sends_key_and_uses_cache(tmp_path):
    client = _Client(_Resp(200, {"videos": [_video(1)]}))
    res = pexels.search_videos("black hole", client, api_key="K", cache_dir=tmp_path, sleep=lambda s: None)
    assert len(res) == 1
    assert client.calls[0][2]["Authorization"] == "K"
    again = pexels.search_videos("black hole", _Client(), api_key="K", cache_dir=tmp_path, sleep=lambda s: None)
    assert len(again) == 1


def test_search_orientation_param(tmp_path):
    client = _Client(_Resp(200, {"videos": []}))
    pexels.search_videos("space", client, api_key="K", cache_dir=tmp_path, orientation="landscape", sleep=lambda s: None)
    assert client.calls[0][1]["orientation"] == "landscape"


def test_429_blocks_following_calls(tmp_path):
    with pytest.raises(PexelsError):
        pexels.search_videos("one", _Client(_Resp(429)), api_key="K", cache_dir=tmp_path,
                             sleep=lambda s: None, now=lambda: 1000.0)
    with pytest.raises(PexelsError):
        pexels.search_videos("two", _Client(), api_key="K", cache_dir=tmp_path,
                             sleep=lambda s: None, now=lambda: 1100.0)


def test_bad_key_raises(tmp_path):
    with pytest.raises(PexelsError):
        pexels.search_videos("one", _Client(_Resp(401)), api_key="bad", cache_dir=tmp_path, sleep=lambda s: None)


def test_hourly_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(pexels, "HOURLY_LIMIT", 2)
    client = _Client(_Resp(200, {"videos": []}), _Resp(200, {"videos": []}))
    kw = dict(api_key="K", cache_dir=tmp_path, sleep=lambda s: None, now=lambda: 10.0)
    pexels.search_videos("q1", client, **kw)
    pexels.search_videos("q2", client, **kw)
    with pytest.raises(PexelsError):
        pexels.search_videos("q3", client, **kw)


def test_stock_interleaves(monkeypatch):
    monkeypatch.setattr(stock.px, "search_videos", lambda *a, **k: [_pix(1), _pix(2)])
    monkeypatch.setattr(stock.pexels, "search_videos", lambda *a, **k: [_pex(10), _pex(11)])
    ids = [c.id for c in stock.search_videos("q", None, pexels_key="K")]
    assert ids == [1, pexels.ID_OFFSET + 10, 2, pexels.ID_OFFSET + 11]


def test_stock_skips_pexels_without_key(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("Pexels nahi bulana chahiye")
    monkeypatch.setattr(stock.px, "search_videos", lambda *a, **k: [_pix(1)])
    monkeypatch.setattr(stock.pexels, "search_videos", boom)
    assert [c.id for c in stock.search_videos("q", None, pexels_key="")] == [1]


def test_stock_pexels_error_falls_back_to_pixabay(monkeypatch):
    def bad(*a, **k):
        raise PexelsError("x")
    monkeypatch.setattr(stock.px, "search_videos", lambda *a, **k: [_pix(1)])
    monkeypatch.setattr(stock.pexels, "search_videos", bad)
    assert [c.id for c in stock.search_videos("q", None, pexels_key="K")] == [1]


def test_stock_pixabay_error_falls_back_to_pexels(monkeypatch):
    def bad(*a, **k):
        raise PixabayError("x")
    monkeypatch.setattr(stock.px, "search_videos", bad)
    monkeypatch.setattr(stock.pexels, "search_videos", lambda *a, **k: [_pex(7)])
    assert [c.id for c in stock.search_videos("q", None, pexels_key="K")] == [pexels.ID_OFFSET + 7]


def test_stock_both_fail_raises(monkeypatch):
    def bad_px(*a, **k):
        raise PixabayError("x")

    def bad_pex(*a, **k):
        raise PexelsError("y")
    monkeypatch.setattr(stock.px, "search_videos", bad_px)
    monkeypatch.setattr(stock.pexels, "search_videos", bad_pex)
    with pytest.raises((PixabayError, PexelsError)):
        stock.search_videos("q", None, pexels_key="K")


def test_download_dispatch(monkeypatch):
    monkeypatch.setattr(stock.px, "download_clip", lambda *a, **k: "pix")
    monkeypatch.setattr(stock.pexels, "download_clip", lambda *a, **k: "pex")
    assert stock.download_clip(_pix(1), None) == "pix"
    assert stock.download_clip(_pex(1), None) == "pex"


def test_long_clips_records_pexels_provider(tmp_path):
    scene = SimpleNamespace(number=1, duration=5.0, search_query="black hole", visual_description="a black hole")
    board = SimpleNamespace(title="T", scenes=[scene])
    cand = StockCandidate(id=pexels.ID_OFFSET + 5, page_url="https://p/5", tags="t", duration=8.0,
                          url="u", width=1920, height=1080, author="Ali")
    clips, report = collect_long_clips(
        board, None,
        search_fn=lambda q, c, **kw: [cand],
        download_fn=lambda ch, c, **kw: tmp_path / "x.mp4",
        sleep=lambda s: None, throttle=0, check_fn=lambda p: True, progress=lambda m: None,
    )
    assert clips[0].provider == "Pexels"
    assert clips[0].license == "Pexels License"
    assert clips[0].author == "Ali"
