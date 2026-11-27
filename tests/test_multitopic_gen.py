import pytest

from app.services import multitopic as mt
from app.services import multitopic_ai as ai
from app.services import multitopic_gen as gen
from app.services import multitopic_state as ms
from app.services.long_script import ChapterDraft, LongConfig, LongScriptError, SceneDraft
import re


def approved_state(minutes=10, topics=("Moon", "Mars")):
    s = ms.new_state(mt.build_plan("Space", list(topics), minutes), "English")
    s = ms.set_outline(s, ai.MultiOutline(title="Space Story", hook="Look up.", topics=[
        ai.OutlineTopic(title=t, summary=f"About {t}", key_points=["a", "b"]) for t in topics]))
    return ms.approve(s)


class FakeClient:
    def __init__(self, fail_on=None):
        self.fail_on, self.calls = fail_on, []

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        m = re.search(r"write chapter (\d+) of", prompt)
        idx = int(m.group(1))
        self.calls.append(idx)
        if self.fail_on == idx:
            self.fail_on = None
            raise RuntimeError("gemini down")
        words = int(re.search(r"about (\d+) spoken words", prompt).group(1))
        scenes, left = [], words
        while left > 0:
            n = min(20, left)
            scenes.append(SceneDraft(narration=" ".join(["word"] * n), visual_description="a view",
                                     search_query="moon surface"))
            left -= n
        return ChapterDraft(scenes=scenes)


def test_one_connected_script_matches_plan(tmp_path):
    state = approved_state()
    script = gen.generate_multi_script(state, FakeClient(), tmp_path, progress=lambda m: None)
    assert [c.title for c in script.chapters] == ["Moon", "Mars"]
    nums = [s.number for s in script.storyboard.scenes]
    assert nums == list(range(1, len(nums) + 1))
    assert script.chapters[0].last_scene + 1 == script.chapters[1].first_scene
    assert script.minutes == 10.0 and (tmp_path / "long_script.json").is_file()


def test_retry_only_failed_topic(tmp_path):
    state = approved_state()
    c = FakeClient(fail_on=2)
    with pytest.raises(LongScriptError):
        gen.generate_multi_script(state, c, tmp_path, progress=lambda m: None)
    st = gen.topic_status(tmp_path, state)
    assert [t["done"] for t in st] == [True, False]
    c.calls.clear()
    gen.generate_multi_script(state, c, tmp_path, progress=lambda m: None)
    assert set(c.calls) == {2}
    assert all(t["done"] for t in gen.topic_status(tmp_path, state))


def test_pipeline_blocked_without_approval(tmp_path):
    state = ms.new_state(mt.build_plan("Space", ["Moon"], 10), "English")
    ms.save_state(tmp_path, state)
    with pytest.raises(ms.NotApprovedError):
        gen.run_multi_pipeline(tmp_path, FakeClient(), None)


def test_stage_list_reuses_long_stages():
    names = [n for n, _ in gen.multi_stages()]
    assert names[0] == "script" and "narration" in names and "render" in names and "package" in names


def test_single_topic_works(tmp_path):
    state = approved_state(10, ("Only one",))
    script = gen.generate_multi_script(state, FakeClient(), tmp_path, progress=lambda m: None)
    assert len(script.chapters) == 1