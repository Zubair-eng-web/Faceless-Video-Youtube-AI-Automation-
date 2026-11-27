from dashboard.create_page import validate


def test_short_channel_without_topic_is_allowed():
    assert validate("short", "", "", True) is None


def test_short_without_topic_channel_or_niche_is_blocked():
    assert validate("short", "", "", False) is not None
    assert validate("short", "", "") is not None


def test_short_with_topic_still_ok():
    assert validate("short", "Why Mars looks red", "") is None


def test_long_still_needs_topic_even_with_channel():
    assert validate("long", "", "", True) is not None
    assert validate("long", "Why Mars looks red", "", True) is None