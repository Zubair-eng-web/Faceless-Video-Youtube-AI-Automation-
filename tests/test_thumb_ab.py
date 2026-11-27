from datetime import datetime, timedelta

import pytest
from PIL import Image

from app.services import thumb_ab as ab


def _img(p, size=(1080, 1920)):
    Image.new("RGB", size, (10, 10, 10)).save(p)
    return p


def _frame(video, at, out):
    return _img(out)


def _thumb(frame, text, out, font_path=None, size=(1080, 1920)):
    assert size == (1080, 1920)
    return _img(out, size)


@pytest.fixture
def setup(tmp_path):
    db = tmp_path / "t.db"
    base = _img(tmp_path / "thumb.jpg")
    vs = ab.create_variants(db, 1, base, "v.mp4", ["TEXT B", "TEXT C"], tmp_path / "out",
                            duration=40, frame_fn=_frame, thumb_fn=_thumb)
    return db, vs


def test_create_makes_three_and_is_idempotent(setup, tmp_path):
    db, vs = setup
    assert [v["label"] for v in vs] == ["A", "B", "C"]
    assert vs[1]["frame_at"] == 10.0 and vs[2]["frame_at"] == 24.0
    again = ab.create_variants(db, 1, tmp_path / "thumb.jpg", "v.mp4", ["X"], tmp_path / "o2",
                               duration=40, frame_fn=_frame, thumb_fn=_thumb)
    assert len(again) == 3


def test_rotation_flow_and_winner(setup):
    db, _ = setup
    uploaded = []
    fn = lambda svc, vid, path: uploaded.append(path)
    t0 = datetime(2026, 1, 1)
    assert ab.rotate(db, 1, "yt1", None, 100, now=t0, set_fn=fn)["action"] == "started"
    assert ab.rotate(db, 1, "yt1", None, 110, now=t0 + timedelta(hours=10), set_fn=fn)["action"] == "wait"
    assert ab.rotate(db, 1, "yt1", None, 200, now=t0 + timedelta(hours=48), set_fn=fn)["label"] == "B"
    assert ab.rotate(db, 1, "yt1", None, 500, now=t0 + timedelta(hours=96), set_fn=fn)["label"] == "C"
    assert ab.rotate(db, 1, "yt1", None, 520, now=t0 + timedelta(hours=144), set_fn=fn)["action"] == "complete"
    assert len(uploaded) == 2
    rep = ab.report(db, 1)
    assert rep["winner"]["label"] == "B"          # 300 views / 2 din
    assert ab.rotate(db, 1, "yt1", None, 520, now=t0 + timedelta(hours=200), set_fn=fn)["action"] == "complete"


def test_no_clear_winner_when_close(setup):
    db, _ = setup
    t0 = datetime(2026, 1, 1)
    fn = lambda *a: None
    ab.rotate(db, 1, "y", None, 0, now=t0, set_fn=fn)
    ab.rotate(db, 1, "y", None, 100, now=t0 + timedelta(hours=48), set_fn=fn)
    ab.rotate(db, 1, "y", None, 205, now=t0 + timedelta(hours=96), set_fn=fn)
    ab.rotate(db, 1, "y", None, 300, now=t0 + timedelta(hours=144), set_fn=fn)
    assert ab.report(db, 1)["winner"] is None


def test_upload_failure_rolls_back(setup):
    db, _ = setup
    t0 = datetime(2026, 1, 1)
    ab.rotate(db, 1, "y", None, 0, now=t0, set_fn=lambda *a: None)

    def boom(*a):
        raise RuntimeError("upload fail")
    with pytest.raises(RuntimeError):
        ab.rotate(db, 1, "y", None, 50, now=t0 + timedelta(hours=48), set_fn=boom)
    ok = ab.rotate(db, 1, "y", None, 60, now=t0 + timedelta(hours=49), set_fn=lambda *a: None)
    assert ok["action"] == "rotated"               # window abhi bhi khuli thi, dobara koshish chali


def test_apply_winner(setup):
    db, _ = setup
    t0 = datetime(2026, 1, 1)
    fn = lambda *a: None
    for h, v in [(0, 0), (48, 100), (96, 400), (144, 500)]:
        ab.rotate(db, 1, "y", None, v, now=t0 + timedelta(hours=h), set_fn=fn)
    got = []
    w = ab.apply_winner(db, 1, "y", None, set_fn=lambda s, i, p: got.append(p))
    assert w["label"] == "B" and got[0].endswith("thumb_B.jpg")
    assert ab.rotate(db, 1, "y", None, 1, now=t0, set_fn=fn)["action"] == "done"


def test_needs_two_variants(tmp_path):
    with pytest.raises(ab.ThumbABError):
        ab.rotate(tmp_path / "e.db", 9, "y", None, 0)
