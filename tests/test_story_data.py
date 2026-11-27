from app.services import story_data as sd

TEXT = """Chapter 1: The Storm

Ali walked to the old harbor at dawn. The sea was angry.

Sara waited at the lighthouse and watched the waves.

Chapter 2: The Lighthouse

Ali reached the lighthouse. Sara opened the heavy door.

They climbed the stairs together in silence."""


def make():
    return sd.build_story("Sea Tale", TEXT, characters=[sd.Character(name="Ali", role="sailor"), sd.Character(name="Sara")],
                          locations=[sd.Location(name="harbor"), sd.Location(name="lighthouse")], max_scene_words=10)


def test_split_chapters_headings():
    ch = sd.split_chapters(TEXT)
    assert len(ch) == 2
    assert ch[0][0].startswith("Chapter 1")


def test_no_heading_single_chapter():
    assert len(sd.split_chapters("Part of the story begins here.\n\nMore text.")) == 1
    assert sd.split_chapters("") == []


def test_build_story_numbers_and_mentions():
    s = make()
    scenes = [x for c in s.chapters for x in c.scenes]
    assert [x.number for x in scenes] == [1, 2, 3]
    assert scenes[0].characters == ["Ali"] and scenes[0].location == "harbor"
    assert scenes[1].characters == ["Sara"] and scenes[1].location == "lighthouse"
    assert scenes[2].characters == ["Ali", "Sara"] and scenes[2].location == "lighthouse"


def test_compact_summary_upto():
    s = make()
    assert "Ch1" in sd.compact_summary(s, upto=2) and "Ch2" not in sd.compact_summary(s, upto=2)
    full = sd.compact_summary(s)
    assert "Ch1" in full and "Ch2" in full and "Ali (sailor)" in full


def test_continuation_context():
    s = make()
    ctx = sd.continuation_context(s, 2)
    assert ctx["previous_tail"].endswith("waves.")
    assert ctx["location"] == "lighthouse"
    assert {c["name"] for c in ctx["characters"]} == {"Ali", "Sara"}
    assert "Ch2" not in ctx["summary"]
    assert sd.continuation_context(s, 1)["previous_tail"] == ""


def test_unknown_chapter_raises():
    import pytest
    with pytest.raises(ValueError):
        sd.continuation_context(make(), 9)


def test_split_parts_and_part_story():
    s = make()
    assert sd.split_parts(s, 40) == [[1, 2]]
    assert sd.split_parts(s, 2) == [[1], [2]]
    p = sd.part_story(s, [2], 2, 2)
    assert len(p.chapters) == 1 and p.part == 2 and p.parts_total == 2
    assert len(s.chapters) == 2


def test_add_character_updates_existing():
    s = make()
    sd.add_character(s, "ali", role="captain")
    assert len(s.characters) == 2 and s.characters[0].role == "captain"


def test_save_load_roundtrip(tmp_path):
    s = make()
    sd.save_story(tmp_path / "run", s)
    assert sd.load_story(tmp_path / "run") == s
    assert sd.load_story(tmp_path / "none") is None
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / sd.STORY_FILE).write_text("{oops", encoding="utf-8")
    assert sd.load_story(tmp_path / "bad") is None


def test_clip_and_stats():
    assert sd.clip("a b c d", 2) == "a b..."
    st = sd.story_stats(make())
    assert st["chapters"] == 2 and st["scenes"] == 3