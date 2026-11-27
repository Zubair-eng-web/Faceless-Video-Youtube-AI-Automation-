import pytest

from app.services import multitopic as mt
from app.services import multitopic_ai as ai
from app.services import multitopic_state as ms
from dashboard import multi_panel as mp


def state_for(topics=("Moon", "Mars"), minutes=10):
    dur = mt.allocate(minutes * 60, [1] * len(topics))
    s = ms.new_state(mp.make_plan("Space", topics, minutes, dur), "English")
    s = ms.set_outline(s, ai.MultiOutline(title="T", hook="H", topics=[
        ai.OutlineTopic(title=t, summary="s", key_points=["a"]) for t in topics]))
    return s, dur


def test_points_roundtrip():
    assert mp.lines_to_points(" a \n\n b ") == ["a", "b"]
    assert mp.points_to_lines(["a", "b"]) == "a\nb"


def test_ensure_durations():
    assert mp.ensure_durations([], 10, None) == []
    d = mp.ensure_durations(["a", "b", "c"], 15, None)
    assert sum(d) == 900 and len(d) == 3
    assert mp.ensure_durations(["a", "b", "c"], 15, d) == d
    assert sum(mp.ensure_durations(["a", "b"], 15, d)) == 900


def test_problem_messages():
    d = mt.allocate(600, [1, 1])
    assert mp.problem("", ["a", "b"], 10, d)
    assert mp.problem("x", [], 10, [])
    assert mp.problem("x", ["a", "a"], 10, d)
    assert mp.problem("x", ["a", "b"], 10, d) is None
    assert mp.problem("x", ["a", "b"], 10, [100, 100])


def test_sync_state_rules():
    s, d = state_for()
    ms.approve(s)
    assert mp.sync_state(s, "Space", ["Moon", "Mars"], 10, d, "English") is s and ms.is_approved(s)
    assert mp.sync_state(s, "Space", ["Moon", "Mars"], 15, mt.allocate(900, [1, 1]), "English") is None
    assert mp.sync_state(s, "Other", ["Moon", "Mars"], 10, d, "English") is None
    out = mp.sync_state(s, "Space", ["Moon", "Mars"], 10, [400, 200], "English")
    assert out is s and not ms.is_approved(s) and s["outline"] is not None
    out = mp.sync_state(s, "Space", ["Moon", "Sun"], 10, [300, 300], "English")
    assert out["outline"] is None


def test_apply_outline_edits_only_when_changed():
    s, _ = state_for()
    ms.approve(s)
    assert mp.apply_outline_edits(s, "T", "H", ["s", "s"], ["a", "a"]) is False
    assert ms.is_approved(s)
    assert mp.apply_outline_edits(s, "T2", "H", ["s", "new"], ["a", "x\ny"]) is True
    assert s["outline"]["title"] == "T2" and s["outline"]["topics"][1]["key_points"] == ["x", "y"]
    assert not ms.is_approved(s)
    with pytest.raises(ValueError):
        mp.apply_outline_edits(s, " ", "H", ["s", "s"], ["a", "a"])


def _app():
    from dashboard.create_page import page_create

    class C:
        def channels(self):
            return [{"id": 1, "name": "Space", "niche": "s", "language": "English"}]

        def _request(self, *a, **k):
            raise RuntimeError("no network")

    page_create(C())


def _labels(at):
    return [b.label for b in at.button]


def test_create_page_modes():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app, default_timeout=20).run()
    assert not at.exception and "Video banayen" in _labels(at)  # Short pehle jaisa
    at.radio(key="cv_kind").set_value("Long (16:9, 3-20 minute)").run()
    assert not at.exception and "Video banayen" in _labels(at)  # Single Long pehle jaisa
    at.radio(key="cv_mode").set_value("Multi-Topic Builder").run()
    assert not at.exception
    labels = _labels(at)
    assert "AI se topics suggest karo" in labels and "Add Topic" in labels
    assert "Video banayen" not in labels
    assert [b for b in at.button if b.label == "Multi-Topic video banayen"][0].disabled