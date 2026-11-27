import pytest

from app.services import multitopic as mt
from app.services import multitopic_ai as ai
from app.services import multitopic_state as ms


def make_state():
    plan = mt.build_plan("Space", ["Moon", "Mars"], 10)
    return ms.new_state(plan, "English")


def make_outline():
    return ai.MultiOutline(title="T", hook="H", topics=[
        ai.OutlineTopic(title="Moon", summary="s1", key_points=["a"]),
        ai.OutlineTopic(title="Mars", summary="s2", key_points=["b"])])


def test_cannot_approve_without_outline():
    with pytest.raises(ValueError):
        ms.approve(make_state())


def test_outline_must_match_topics():
    s = make_state()
    bad = ai.MultiOutline(title="T", topics=[ai.OutlineTopic(title="Sun")])
    with pytest.raises(ValueError):
        ms.set_outline(s, bad)


def test_approve_and_signature(tmp_path):
    s = ms.set_outline(make_state(), make_outline())
    assert not ms.is_approved(s)
    ms.approve(s)
    assert ms.is_approved(s)
    ms.save_state(tmp_path, s)
    assert ms.require_approved(tmp_path)["outline"]["title"] == "T"


def test_edit_removes_approval():
    s = ms.approve(ms.set_outline(make_state(), make_outline()))
    ms.edit_outline(s, hook="New hook")
    assert not ms.is_approved(s) and s["outline"]["hook"] == "New hook"
    ms.approve(s)
    ms.edit_outline_topic(s, 1, summary="changed", key_points=["x", " ", "y"])
    assert not s["approved"] and s["outline"]["topics"][1]["key_points"] == ["x", "y"]
    with pytest.raises(ValueError):
        ms.edit_outline_topic(s, 0, key_points=[" "])
    with pytest.raises(IndexError):
        ms.edit_outline_topic(s, 5, summary="x")
    with pytest.raises(ValueError):
        ms.edit_outline(s, title=" ")


def test_update_plan_rules():
    s = ms.approve(ms.set_outline(make_state(), make_outline()))
    ms.update_plan(s, ["Moon", "Mars"], [400, 200])
    assert not s["approved"] and s["outline"] is not None
    ms.update_plan(s, ["Moon", "Sun"], [300, 300])
    assert s["outline"] is None
    with pytest.raises(ValueError):
        ms.update_plan(s, ["Moon", "Sun"], [100, 100])


def test_require_approved_blocks(tmp_path):
    with pytest.raises(ms.NotApprovedError):
        ms.require_approved(tmp_path)
    s = ms.set_outline(make_state(), make_outline())
    ms.save_state(tmp_path, s)
    with pytest.raises(ms.NotApprovedError):
        ms.require_approved(tmp_path)


def test_tampered_file_loses_approval(tmp_path):
    s = ms.approve(ms.set_outline(make_state(), make_outline()))
    s["outline"]["hook"] = "sneaky"
    ms.save_state(tmp_path, s)
    with pytest.raises(ms.NotApprovedError):
        ms.require_approved(tmp_path)


def test_plan_of_matches_total():
    p = ms.plan_of(make_state())
    assert sum(t["seconds"] for t in p["topics"]) == 600