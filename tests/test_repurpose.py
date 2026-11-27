import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core import db
from app.services import repurpose as rp


def fake_runner(cmd, cwd=None):
    from pathlib import Path
    Path(cmd[-1]).write_bytes(b"x" * 10)


def fake_probe(p):
    return {"duration": 600.0, "width": 1920, "height": 1080}


def test_validate_range():
    assert rp.validate_range(10, 55, 600) == (10.0, 55.0)
    for bad in [(10, 5, 600), (0, 10, 600), (0, 200, 600), (590, 650, 600), ("a", 5, 600)]:
        with pytest.raises(rp.RepurposeError):
            rp.validate_range(*bad)


def test_suggest_windows_in_bounds():
    ws = rp.suggest_windows(600)
    assert len(ws) == 5
    assert all(0 <= w["start"] < w["end"] <= 600 for w in ws)
    assert rp.suggest_windows(10) == []
    one = rp.suggest_windows(40)
    assert len(one) == 1 and one[0]["end"] <= 40


def test_build_args_modes():
    crop = " ".join(rp.build_args("a.mp4", 0, 30, "o.mp4", "crop"))
    blur = " ".join(rp.build_args("a.mp4", 0, 30, "o.mp4", "blur"))
    assert "1080:1920" in crop and "boxblur" not in crop
    assert "boxblur" in blur and "overlay" in blur
    with pytest.raises(rp.RepurposeError):
        rp.build_args("a.mp4", 0, 30, "o.mp4", "zoom")


def test_cut_short_numbers_files(tmp_path):
    src = tmp_path / "video.mp4"
    src.write_bytes(b"v")
    out = tmp_path / "repurpose"
    a = rp.cut_short(src, out, 10, 50, "blur", runner=fake_runner, probe=fake_probe)
    b = rp.cut_short(src, out, 100, 140, "crop", runner=fake_runner, probe=fake_probe)
    assert (a["name"], b["name"]) == ("short_01.mp4", "short_02.mp4")
    names = [c["name"] for c in rp.list_clips(out)]
    assert names == ["short_01.mp4", "short_02.mp4"]
    with pytest.raises(rp.RepurposeError):
        rp.cut_short(tmp_path / "nope.mp4", out, 10, 50, runner=fake_runner, probe=fake_probe)


def test_routes_missing_video_and_file(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    client = TestClient(create_app(db_path=path))
    assert client.get("/videos/999/repurpose").status_code == 404
    vid = db.create_job(path, None, "topic", "English")
    assert client.get("/videos/%s/repurpose" % vid).status_code == 409
    assert client.post("/videos/%s/repurpose" % vid, json={"start": 0, "end": 30}).status_code == 409
    assert client.get("/videos/%s/repurpose/file/evil.mp4" % vid).status_code == 409