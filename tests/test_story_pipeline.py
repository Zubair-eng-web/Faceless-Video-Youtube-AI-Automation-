import pytest

from app.services import story_data as sd
from app.services import story_pipeline as sp
from app.services.long_script import LongConfig

TEXT = """Chapter 1: The Storm

Ali walked to the old harbor at dawn. The sea was angry.

Sara waited at the lighthouse and watched the waves.

Chapter 2: The Lighthouse

Ali reached the lighthouse. Sara opened the heavy door.

They climbed the stairs together in silence."""


class FakeClient:
    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    def generate_json(self, prompt, schema, system=None, temperature=0.7):
        self.calls += 1
        if self.fail:
            raise RuntimeError("boom")
        return schema(items=[sp.SceneVisual(number=i, visual_description=f"visual {i}", search_query=f"query {i}")
                             for i in range(1, 50)])


def story():
    return sd.build_story("Sea Tale", TEXT, characters=[sd.Character(name="Ali"), sd.Character(name="Sara")],
                          locations=[sd.Location(name="harbor"), sd.Location(name="lighthouse")], max_scene_words=10)


def test_build_script_and_resume(tmp_path):
    client = FakeClient()
    script = sp.build_story_script(story(), client, tmp_path, cfg=LongConfig(), progress=lambda m: None)
    scenes = script.storyboard.scenes
    assert len(scenes) == 3
    assert [(c.first_scene, c.last_scene) for c in script.chapters] == [(1, 2), (3, 3)]
    assert scenes[0].search_query == "query 1" and scenes[0].visual_description == "visual 1"
    assert script.storyboard.hook.startswith("Ali walked to the old harbor")
    assert script.minutes > 0 and client.calls == 2
    for name in ("long_script.json", "storyboard.json", "story_visuals_01.json", "story_visuals_02.json"):
        assert (tmp_path / name).is_file()
    sp.build_story_script(story(), client, tmp_path, cfg=LongConfig(), progress=lambda m: None)
    assert client.calls == 2  # visuals cache se


def test_gemini_failure_uses_fallback(tmp_path):
    script = sp.build_story_script(story(), FakeClient(fail=True), tmp_path, cfg=LongConfig(), progress=lambda m: None)
    assert script.storyboard.scenes[0].search_query == "harbor"
    assert script.warnings
    assert not (tmp_path / "story_visuals_01.json").exists()


def test_chapter_selection_and_part_title(tmp_path):
    s = story()
    s.part, s.parts_total = 2, 2
    script = sp.build_story_script(s, FakeClient(), tmp_path, cfg=LongConfig(), progress=lambda m: None, chapters=[2])
    assert len(script.storyboard.scenes) == 1
    assert script.storyboard.title == "Sea Tale - Part 2"
    assert script.storyboard.scenes[0].search_query == "query 3"


def test_parts_for():
    assert sp.parts_for(story(), LongConfig()) == [[1, 2]]
    assert sp.parts_for(story(), LongConfig(max_scenes=2)) == [[1], [2]]
    assert sp.estimate_scenes(story(), LongConfig()) == 3


def test_stages_skip_factcheck():
    assert [n for n, _ in sp.story_stages()] == ["script", "validate", "narration", "clips", "render", "quality", "package"]


def test_run_requires_story(tmp_path):
    with pytest.raises(sp.StoryError):
        sp.run_story_pipeline(tmp_path, None, None)


def test_run_wiring(tmp_path, monkeypatch):
    sd.save_story(tmp_path, story())
    seen = {}
    monkeypatch.setattr(sp.lp, "run_stages", lambda c, stages=None: seen.update(c=c, stages=stages))
    monkeypatch.setattr(sp.lp, "to_result", lambda c: "RESULT")
    assert sp.run_story_pipeline(tmp_path, "client", "http", voice="v") == "RESULT"
    assert seen["c"].topic == "Sea Tale" and seen["c"].voice == "v" and seen["c"].chapters is None
    assert seen["stages"][0][0] == "script"