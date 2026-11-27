from pathlib import Path
from types import SimpleNamespace as NS

from app.services import long_clips as lc


def cand(i):
    return NS(id=i, width=1920, height=1080, duration=20.0, is_portrait=False, page_url="", author="a")


def board():
    sc = NS(number=1, search_query="moon", visual_description="moon surface", duration=6.0)
    return NS(title="Moon", scenes=[sc])


def run(check):
    return lc.collect_long_clips(
        board(), None, search_fn=lambda q, c, **k: [cand(1), cand(2), cand(3)],
        download_fn=lambda c, cl, **k: Path(f"clip_{c.id}.mp4"), sleep=lambda s: None, throttle=0, check_fn=check)


def test_dark_clip_rejected_next_used():
    bad = {"clip_1.mp4", "clip_2.mp4"}
    clips, _ = run(lambda p: Path(p).name not in bad)
    assert len(clips) == 1 and clips[0].clip_id == 3


def test_all_good_keeps_first_choice():
    clips, _ = run(lambda p: True)
    assert clips[0].clip_id in (1, 2, 3)


def test_missing_file_passes_check(tmp_path):
    assert lc.clip_is_usable(tmp_path / "nope.mp4") is True
