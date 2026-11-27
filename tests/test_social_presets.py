import pytest

from app.services import social_presets as sp

GOOD = {
    "title": "Space facts", "description": "Hello #space", "tags": ["space", "facts"],
    "width": 1920, "height": 1080, "thumbnail": "t.jpg", "credits_ok": True,
    "synthetic_disclosure": True, "facts_reviewed": True, "owner_approved": True,
}


def fields(preset, meta):
    return {i["field"] for i in sp.validate_metadata(preset, meta)}


def test_three_presets():
    assert {p["key"] for p in sp.list_presets()} == {"youtube_long", "youtube_short", "square_1x1"}


def test_preset_for_size():
    assert sp.preset_for_size(1080, 1920) == "youtube_short"
    assert sp.preset_for_size(10, 10) is None


def test_unknown_preset():
    with pytest.raises(ValueError):
        sp.get_preset("x")


def test_good_metadata_ready():
    assert sp.publishing_checklist("youtube_long", GOOD)["ready"] is True


def test_title_too_long_and_empty():
    assert "title" in fields("youtube_long", dict(GOOD, title="a" * 101))
    assert "title" in fields("youtube_long", dict(GOOD, title=""))


def test_angle_brackets_rejected():
    assert "description" in fields("youtube_long", dict(GOOD, description="a < b"))


def test_too_many_hashtags():
    desc = " ".join("#t%d" % i for i in range(16))
    assert "hashtags" in fields("youtube_long", dict(GOOD, description=desc))


def test_tags_too_long():
    assert "tags" in fields("youtube_long", dict(GOOD, tags=["x" * 50] * 12))


def test_wrong_size():
    assert "size" in fields("youtube_long", dict(GOOD, width=1080, height=1920))


def test_short_duration_limit():
    meta = dict(GOOD, width=1080, height=1920, duration_seconds=200)
    assert "duration" in fields("youtube_short", meta)


def test_owner_approval_required():
    r = sp.publishing_checklist("youtube_long", dict(GOOD, owner_approved=False))
    assert r["ready"] is False
    assert [i for i in r["items"] if i["key"] == "owner_approved"][0]["ok"] is False