import json
from pathlib import Path

import pytest

from app.core.models import Scene, Storyboard
from app.services import scene_edit as se
from app.services import scene_render as sr
from app.services import video_editor as ve
from app.services.pixabay import SceneClip


def make_run(tmp_path, n=3):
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


def probe(path):
    return {"width": 1080, "height": 1920, "duration": 12.0}


def test_settings_defaults_and_update(tmp_path):
    assert sr.load_settings(tmp_path) == sr.DEFAULTS
    cfg = sr.update_settings(tmp_path, transition=0.5, transition_type="dissolve", music_volume=0.1)
    assert cfg["transition"] == 0.5 and cfg["transition_type"] == "dissolve" and cfg["music_volume"] == 0.1
    assert sr.load_settings(tmp_path) == cfg
    sr.update_settings(tmp_path, music_volume=None)
    assert sr.load_settings(tmp_path)["music_volume"] is None


def test_settings_validation(tmp_path):
    for bad in ({"transition": 5}, {"transition": 0.0}, {"transition_type": "bogus"},
                {"music_volume": 2}, {"duck": "yes"}, {"foo": 1}):
        with pytest.raises(se.SceneEditError):
            sr.update_settings(tmp_path, **bad)


def test_render_passes_params(tmp_path):
    calls = []

    def fake(board, clips, vo, out_dir, **kw):
        calls.append(kw)
        return "video.mp4"

    sr.update_settings(tmp_path, transition=0.5, duck=False, sfx=False)
    assert sr.render_with_settings("b", "c", "v", tmp_path, render_impl=fake, branding="B") == "video.mp4"
    kw = calls[0]
    assert kw["transition"] == 0.5 and kw["duck"] is False and kw["sfx"] is False
    assert kw["branding"] == "B" and "music_volume" not in kw
    sr.update_settings(tmp_path, music_volume=0.0)
    sr.render_with_settings("b", "c", "v", tmp_path, render_impl=fake)
    assert calls[1]["music_volume"] == 0.0


def test_transition_type_is_applied_and_restored(tmp_path):
    original = ve.build_filter_complex
    seen = []

    def fake(board, clips, vo, out_dir, **kw):
        seen.append(ve.build_filter_complex([3.0, 3.0, 3.0], 0.3))
        return "x"

    sr.update_settings(tmp_path, transition_type="dissolve")
    sr.render_with_settings(None, None, None, tmp_path, render_impl=fake)
    assert "transition=dissolve" in seen[0]
    assert "transition=slideleft" not in seen[0]
    assert ve.build_filter_complex is original


def test_auto_keeps_default_cycle(tmp_path):
    seen = []

    def fake(board, clips, vo, out_dir, **kw):
        seen.append(ve.build_filter_complex([3.0, 3.0, 3.0], 0.3))
        return "x"

    sr.render_with_settings(None, None, None, tmp_path, render_impl=fake)
    assert "transition=fade" in seen[0] and "transition=slideleft" in seen[0]


def test_transition_restored_after_error(tmp_path):
    original = ve.build_filter_complex

    def boom(board, clips, vo, out_dir, **kw):
        raise RuntimeError("boom")

    sr.update_settings(tmp_path, transition_type="fadeblack")
    with pytest.raises(RuntimeError):
        sr.render_with_settings(None, None, None, tmp_path, render_impl=boom)
    assert ve.build_filter_complex is original


def test_replace_clip_with_video(tmp_path):
    run = make_run(tmp_path)
    src = tmp_path / "mine.mp4"
    src.write_bytes(b"video")
    info = sr.replace_clip(run, 2, src, "own work", True, author="me", probe_fn=probe)
    clips = {c.scene_number: c for c in se.load_state(run)[1]}
    c2 = clips[2]
    assert c2.provider == "Custom" and c2.license == "own work" and c2.author == "me"
    assert c2.portrait is True and Path(c2.path).exists() and "custom_assets" in c2.path
    assert clips[1].clip_id == 101 and clips[3].clip_id == 103
    assert (run / "voiceover.json").exists()
    assert (run / "scene_edit_backups").is_dir()
    assert info["warning"] is None


def test_replace_clip_validation(tmp_path):
    run = make_run(tmp_path)
    src = tmp_path / "mine.mp4"
    src.write_bytes(b"video")
    txt = tmp_path / "notes.txt"
    txt.write_text("x")
    with pytest.raises(se.SceneEditError):
        sr.replace_clip(run, 1, src, "own", False, probe_fn=probe)
    with pytest.raises(se.SceneEditError):
        sr.replace_clip(run, 1, src, "", True, probe_fn=probe)
    with pytest.raises(se.SceneEditError):
        sr.replace_clip(run, 1, txt, "own", True, probe_fn=probe)
    with pytest.raises(se.SceneEditError):
        sr.replace_clip(run, 9, src, "own", True, probe_fn=probe)
    with pytest.raises(se.SceneEditError):
        sr.replace_clip(run, 1, tmp_path / "none.mp4", "own", True, probe_fn=probe)


def test_replace_clip_with_image_uses_ffmpeg(tmp_path):
    run = make_run(tmp_path)
    img = tmp_path / "pic.png"
    img.write_bytes(b"png")
    cmds = []

    def runner(cmd, cwd=None):
        cmds.append(cmd)
        Path(cmd[-1]).write_bytes(b"mp4")

    sr.replace_clip(run, 1, img, "own work", True, runner=runner, probe_fn=probe)
    assert "-loop" in cmds[0] and cmds[0][-1].endswith(".mp4")
    c1 = [c for c in se.load_state(run)[1] if c.scene_number == 1][0]
    assert c1.path.endswith(".mp4") and Path(c1.path).exists()


def test_last_voice_and_rerender_wiring(tmp_path, monkeypatch):
    run = make_run(tmp_path)
    (run / "voiceover.json").write_text(json.dumps({"voice": "ur-PK-UzmaNeural"}), encoding="utf-8")
    se.delete_scene(run, 1)
    assert not (run / "voiceover.json").exists()
    assert se.last_voice(run) == "ur-PK-UzmaNeural"

    captured = {}

    def fake_redo(run_dir, edits=(), progress=print, **kw):
        captured.update(kw)
        return "done"

    voices = []

    def fake_gen(*a, **k):
        voices.append(k.get("voice"))
        return "vo"

    monkeypatch.setattr("app.services.redo.redo_run", fake_redo)
    monkeypatch.setattr("app.pipeline.generate_voiceover", fake_gen)
    assert se.rerender(run) == "done"
    assert captured["render_fn"] is sr.render_with_settings
    assert captured["voiceover_fn"]("board", "dir", voice=None) == "vo"
    assert voices == ["ur-PK-UzmaNeural"]


def test_custom_assets_are_not_counted_as_licensed(tmp_path):
    from app.services import asset_index as ai
    d = tmp_path / "output" / "runs" / "r1" / "custom_assets"
    d.mkdir(parents=True)
    (d / "scene_01.mp4").write_bytes(b"1")
    items = ai.build_index(str(tmp_path / "output"), str(tmp_path / "nomusic"), str(tmp_path / "n.db"))
    assert len(items) == 1 and not ai.is_licensed(items[0])