import json

import pytest

from app.core.models import Scene, Storyboard
from app.services import scene_edit as se
from app.services.pixabay import SceneClip


def make_run(tmp_path, n=4):
    scenes = [Scene(number=i, narration="line %d" % i, visual_description="v%d" % i,
                    search_query="q%d" % i, duration=3.0) for i in range(1, n + 1)]
    board = Storyboard(title="T", hook="H", language="English", scenes=scenes)
    clips = [SceneClip(scene_number=i, clip_id=100 + i, path="c%d.mp4" % i, query="q%d" % i,
                       width=1080, height=1920, duration=10.0, portrait=True,
                       page_url="u", author="a", provider="Pixabay", license="Pixabay License")
             for i in range(1, n + 1)]
    run = tmp_path / "run"
    run.mkdir()
    (run / "storyboard.json").write_text(board.model_dump_json(), encoding="utf-8")
    (run / "clips.json").write_text("[" + ",".join(c.model_dump_json() for c in clips) + "]", encoding="utf-8")
    (run / "voiceover.json").write_text("{}", encoding="utf-8")
    return run


def state(run):
    b, c = se.load_state(run)
    return [s.narration for s in b.scenes], [(x.scene_number, x.clip_id) for x in c]


def test_move_renumbers_scenes_and_clips(tmp_path):
    run = make_run(tmp_path)
    se.move_scene(run, 4, 1)
    narr, clips = state(run)
    assert narr == ["line 4", "line 1", "line 2", "line 3"]
    assert clips == [(1, 104), (2, 101), (3, 102), (4, 103)]


def test_duplicate_copies_scene_and_clip(tmp_path):
    run = make_run(tmp_path)
    se.duplicate_scene(run, 2)
    narr, clips = state(run)
    assert narr == ["line 1", "line 2", "line 2", "line 3", "line 4"]
    assert [c[1] for c in clips] == [101, 102, 102, 103, 104]


def test_delete(tmp_path):
    run = make_run(tmp_path)
    se.delete_scene(run, 2)
    narr, clips = state(run)
    assert narr == ["line 1", "line 3", "line 4"]
    assert [c[0] for c in clips] == [1, 2, 3]


def test_cannot_delete_last_scene(tmp_path):
    run = make_run(tmp_path, n=1)
    with pytest.raises(se.SceneEditError):
        se.delete_scene(run, 1)


def test_swap_clips_keeps_text(tmp_path):
    run = make_run(tmp_path)
    se.swap_clips(run, 1, 3)
    narr, clips = state(run)
    assert narr == ["line 1", "line 2", "line 3", "line 4"]
    assert dict(clips)[1] == 103 and dict(clips)[3] == 101


def test_unknown_scene(tmp_path):
    run = make_run(tmp_path)
    with pytest.raises(se.SceneEditError):
        se.move_scene(run, 9, 1)


def test_backup_made_and_voiceover_removed(tmp_path):
    run = make_run(tmp_path)
    se.delete_scene(run, 1)
    assert not (run / "voiceover.json").exists()
    backups = list((run / "scene_edit_backups").iterdir())
    assert len(backups) == 1
    assert (backups[0] / "voiceover.json").exists()
    assert json.loads((backups[0] / "storyboard.json").read_text(encoding="utf-8"))["scenes"][0]["number"] == 1


def test_missing_storyboard(tmp_path):
    with pytest.raises(se.SceneEditError):
        se.load_state(tmp_path)