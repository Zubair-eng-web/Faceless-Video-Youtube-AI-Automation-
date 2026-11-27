import pytest

from app.services import multitopic as m


def test_clean_topics_dedup_and_limit():
    assert m.clean_topics([" a ", "A", "", "b"]) == ["a", "b"]
    assert len(m.clean_topics([f"t{i}" for i in range(12)])) == 8


def test_add_remove_edit_limits():
    t = ["a"]
    assert m.add_topic(t, "b") == ["a", "b"]
    with pytest.raises(ValueError):
        m.add_topic(t, "A")
    with pytest.raises(ValueError):
        m.add_topic(t, "  ")
    with pytest.raises(ValueError):
        m.add_topic([f"t{i}" for i in range(8)], "x")
    with pytest.raises(ValueError):
        m.remove_topic(["a"], 0)
    assert m.remove_topic(["a", "b"], 0) == ["b"]
    assert m.edit_topic(["a", "b"], 1, "c") == ["a", "c"]
    with pytest.raises(ValueError):
        m.edit_topic(["a", "b"], 1, "a")


def test_move_topic():
    assert m.move_topic(["a", "b", "c"], 0, 1) == ["b", "a", "c"]
    assert m.move_topic(["a", "b", "c"], 0, -1) == ["a", "b", "c"]
    assert m.move_topic(["a", "b", "c"], 2, -1) == ["a", "c", "b"]


@pytest.mark.parametrize("minutes", [10, 15, 20])
@pytest.mark.parametrize("n", [1, 2, 3, 5, 8])
def test_allocate_sums_exactly(minutes, n):
    d = m.allocate(minutes * 60, [1] * n)
    assert sum(d) == minutes * 60 and min(d) >= 60 and len(d) == n


def test_allocate_follows_weights():
    d = m.allocate(600, [3, 1, 1])
    assert d[0] > d[1] and d[1] == d[2] and sum(d) == 600


def test_adjust_keeps_total_and_min():
    d = m.allocate(900, [1, 1, 1])
    out = m.adjust(d, 0, 500)
    assert out[0] == 500 and sum(out) == 900 and min(out) >= 60
    out = m.adjust(d, 1, 10)
    assert out[1] == 60 and sum(out) == 900
    out = m.adjust(d, 2, 10_000)
    assert sum(out) == 900 and min(out) >= 60
    assert m.adjust([600], 0, 100) == [600]


def test_validate_plan():
    d = m.allocate(600, [1, 1])
    assert m.validate_plan(["a", "b"], d, 10) is None
    assert m.validate_plan(["a", "b"], [100, 100], 10)
    assert m.validate_plan(["a", "b"], d, 7)
    assert m.validate_plan([], [], 10)
    assert m.validate_plan(["a", "b"], [d[0]], 10)


def test_build_plan_and_text():
    p = m.build_plan("Space", ["Moon", "Mars", "Sun"], 15)
    assert sum(t["seconds"] for t in p["topics"]) == 900
    assert p["topics"][0]["words"] == m.words_for(p["topics"][0]["seconds"])
    with pytest.raises(ValueError):
        m.build_plan("", ["a"], 10)
    with pytest.raises(ValueError):
        m.build_plan("x", [], 10)
    assert m.fmt(125) == "2:05"