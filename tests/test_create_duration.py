from dashboard.create_page import CUSTOM, duration_choices, estimate, pretty, resolve_duration


def test_short_choices_and_values():
    ch = duration_choices("short")
    assert ch[-1] == CUSTOM and "1 minute" in ch
    assert resolve_duration("short", "1 minute")[0] == 60
    assert resolve_duration("short", "30 second")[0] == 30


def test_long_choices_cover_3_to_20():
    ch = duration_choices("long")
    assert "3 minute" in ch and "20 minute" in ch and ch[-1] == CUSTOM
    assert resolve_duration("long", "12 minute")[1] == 12.0


def test_custom_is_clamped():
    assert resolve_duration("short", CUSTOM, 500)[0] == 90
    assert resolve_duration("short", CUSTOM, 1)[0] == 15
    assert resolve_duration("long", CUSTOM, 99)[1] == 20.0
    assert resolve_duration("long", CUSTOM, 1)[1] == 3.0


def test_text_helpers():
    assert pretty("short", 60, 10) == "1 minute"
    assert pretty("short", 30, 10) == "30 second"
    assert pretty("long", 40, 8.0) == "8 minute"
    assert "minute" in estimate("long", 40, 10.0) and "minute" in estimate("short", 40, 10.0)