import pytest

from app.services import multitopic as mt
from app.services import multitopic_ai as ai


class Fake:
    def __init__(self, *answers, fail=False):
        self.answers, self.fail, self.calls = list(answers), fail, 0

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.calls += 1
        if self.fail:
            raise RuntimeError("down")
        return self.answers.pop(0)


def test_suggest_filters_existing_and_limits():
    c = Fake(ai.Suggestions(topics=["Moon", "moon", "Mars", "Sun", "Venus"]))
    out = ai.suggest_topics(c, "Space", n=2, existing=["Moon"])
    assert out == ["Mars", "Sun"] and c.calls == 1


def test_suggest_needs_main_topic():
    with pytest.raises(ValueError):
        ai.suggest_topics(Fake(), " ", 3)


def test_weights_from_ai_and_fallbacks():
    good = ai.Weights(items=[ai.TopicWeight(topic="a", complexity=5, importance=5),
                             ai.TopicWeight(topic="B", complexity=1, importance=1)])
    assert ai.weigh_topics(Fake(good), "x", ["a", "b"]) == [10.0, 2.0]
    assert ai.weigh_topics(Fake(fail=True), "x", ["a", "b"]) == [1.0, 1.0]
    partial = ai.Weights(items=[ai.TopicWeight(topic="a")])
    assert ai.weigh_topics(Fake(partial), "x", ["a", "b"]) == [1.0, 1.0]
    c = Fake()
    assert ai.weigh_topics(c, "x", ["only"]) == [1.0] and c.calls == 0


def test_score_is_clamped():
    assert ai.score(ai.TopicWeight(topic="a", complexity=99, importance=-4)) == 6.0


def test_smart_plan_total_matches():
    w = ai.Weights(items=[ai.TopicWeight(topic="a", complexity=5, importance=5),
                          ai.TopicWeight(topic="b", complexity=1, importance=1)])
    p = ai.smart_plan(Fake(w), "Space", ["a", "b"], 10)
    assert sum(t["seconds"] for t in p["topics"]) == 600
    assert p["topics"][0]["seconds"] > p["topics"][1]["seconds"]


def test_outline_keeps_order_and_caches(tmp_path):
    plan = mt.build_plan("Space", ["Moon", "Mars"], 10)
    res = ai.MultiOutline(title="T", hook="H", topics=[
        ai.OutlineTopic(title="mars", summary="s2", key_points=["k"]),
        ai.OutlineTopic(title="moon", summary="s1", key_points=["k"])])
    c = Fake(res)
    o = ai.build_outline(c, plan, run_dir=tmp_path)
    assert [t.title for t in o.topics] == ["Moon", "Mars"]
    assert o.topics[0].summary == "s1" and o.title == "T"
    o2 = ai.build_outline(c, plan, run_dir=tmp_path)
    assert c.calls == 1 and o2.title == "T"