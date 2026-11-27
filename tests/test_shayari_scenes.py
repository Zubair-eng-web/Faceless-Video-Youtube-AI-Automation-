import pytest

from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_ledger as led
from app.services import shayari_scenes as sc
from app.services import shayari_text as st
from app.services import short_clips
from app.services import tts
from app.services.pixabay import ClipCandidate, SceneClip

OWN = {"type": "original", "confirmed_original": True, "poet": "Me"}
TEXT4 = "a b c\n\nd e f\n\ng h i\n\nj k l"


def poem_of(text=TEXT4):
    return st.build_poem(text, language="English", rights=OWN)


def analysis_of(poem):
    return emo.fallback_analysis(poem)


def test_plan_basic_shape():
    poem = poem_of()
    res = sc.plan(poem, analysis_of(poem), seed=5)
    board = res["board"]
    assert [s.number for s in board.scenes] == [1, 2, 3, 4]
    assert board.language == "English" and board.hook == "a b c"
    for s in board.scenes:
        assert "no visible faces" in s.visual_description and s.search_query and s.duration >= 3.0
    shots = [d["shot"] for d in res["details"]]
    assert all(a != b for a, b in zip(shots, shots[1:]))


def test_plan_uses_imagery_and_query():
    poem = poem_of("the moon\n\nthe sea")
    analysis = {"overall_emotion": "sad", "intensity": 5, "units": [
        {"index": 1, "emotion": "sad", "intensity": 5, "meaning": "The moon hides tears.",
         "imagery": ["moon over lake", "night sky"]},
        {"index": 2, "emotion": "sad", "intensity": 5, "meaning": "", "imagery": []}]}
    res = sc.plan(poem, analysis, seed=1)
    first = res["board"].scenes[0]
    assert "moon over lake, night sky" in first.visual_description
    assert "Evokes: The moon hides tears." in first.visual_description
    assert res["details"][0]["query"] == "moon lake"
    assert res["details"][1]["subject"] in sc.EMOTION_VISUALS["sad"]["motifs"]


def test_plan_durations_from_voiceover():
    poem = poem_of("one two\n\nthree four")
    vo = tts.Voiceover(path="v.mp3", voice="x", duration=9.0, scenes=[
        tts.SceneAudio(number=1, path="a", start_offset=0.0, duration=5.5, words=[]),
        tts.SceneAudio(number=2, path="b", start_offset=5.5, duration=3.5, words=[])])
    board = sc.plan_scenes(poem, analysis_of(poem), vo, seed=2)
    assert [s.duration for s in board.scenes] == [5.5, 3.5]


def test_plan_seed_changes_look():
    poem = poem_of()
    a = [s.visual_description for s in sc.plan(poem, analysis_of(poem), seed=1)["board"].scenes]
    b = [s.visual_description for s in sc.plan(poem, analysis_of(poem), seed=2)["board"].scenes]
    assert a != b
    c = [s.visual_description for s in sc.plan(poem, analysis_of(poem), seed=1)["board"].scenes]
    assert a == c


def test_plan_requires_rights():
    poem = st.build_poem("hello world poem")
    with pytest.raises(core.ShayariError):
        sc.plan(poem, {})


def test_save_plan(tmp_path):
    poem = poem_of()
    sc.save_plan(tmp_path / "run", sc.plan(poem, analysis_of(poem), seed=3))
    assert (tmp_path / "run" / "storyboard.json").is_file()
    assert core.read_json(tmp_path / "run" / "shayari_scenes.json")["seed"] == 3


def test_resolve_visual_mode(monkeypatch):
    assert sc.resolve_visual_mode("stock") == "stock"
    monkeypatch.setattr(sc.settings, "ai_image_fallback", True, raising=False)
    assert sc.resolve_visual_mode(None) == "ai_first"
    monkeypatch.setattr(sc.settings, "ai_image_fallback", False, raising=False)
    assert sc.resolve_visual_mode("auto") == "stock"
    with pytest.raises(ValueError):
        sc.resolve_visual_mode("weird")


def cand(i):
    return ClipCandidate(id=i, page_url="https://p/%d" % i, tags="t", duration=12, url="u%d" % i,
                         width=1080, height=1920, author="auth")


def test_used_clip_ids_from_ledger_and_runs(tmp_path):
    db = tmp_path / "t.db"
    led.record_asset(db, "clip", "Pixabay:42", "p", "Pixabay License", run_dir=tmp_path / "r1")
    led.record_asset(db, "image", "Gemini AI:7", "Gemini AI", "AI generated", run_dir=tmp_path / "keep")
    runs = tmp_path / "runs"
    (runs / "20260101_a").mkdir(parents=True)
    (runs / "20260101_a" / "clips.json").write_text('[{"clip_id": 99}]', encoding="utf-8")
    ids = sc.used_clip_ids(db, runs_root=runs)
    assert ids == {42, 7, 99}
    assert sc.used_clip_ids(db, runs_root=runs, exclude_run=tmp_path / "keep") == {42, 99}


def test_collect_poem_clips_avoids_old_clips_and_records(tmp_path, monkeypatch):
    monkeypatch.setattr(short_clips.settings, "ai_image_fallback", False, raising=False)
    monkeypatch.setattr(short_clips.settings, "veo_enabled", False, raising=False)
    f = tmp_path / "c.mp4"
    f.write_bytes(b"x")
    poem = poem_of("one two\n\nthree four")
    board = sc.plan_scenes(poem, analysis_of(poem), seed=1)
    db = tmp_path / "t.db"
    clips = sc.collect_poem_clips(
        board, None, run_dir=tmp_path / "run", db_path=db, video_id=3, visual_mode="stock", avoid_ids={1},
        search_fn=lambda q, c, api_key=None, cache_dir=None, sleep=None: [cand(1), cand(2), cand(3)],
        download_fn=lambda ch, c, cache_dir=None, sleep=None: f, progress=lambda m: None)
    assert [c.clip_id for c in clips] == [2, 3]
    assert (tmp_path / "run" / "clips.json").is_file()
    assert [a["name"] for a in led.list_assets(db, video_id=3)] == ["Pixabay:2", "Pixabay:3"]


def test_collect_poem_clips_ai_first(tmp_path, monkeypatch):
    monkeypatch.setattr(short_clips.settings, "ai_image_fallback", False, raising=False)
    f = tmp_path / "c.mp4"
    f.write_bytes(b"x")
    poem = poem_of("one two\n\nthree four")
    board = sc.plan_scenes(poem, analysis_of(poem), seed=1)
    msgs = []

    def fake_ai(scene, b):
        if scene.number == 1:
            return SceneClip(scene_number=1, clip_id=777, path=str(f), query="q", width=1080, height=1920,
                             duration=5, portrait=True, page_url="", author="", provider="Gemini AI",
                             license="AI generated")
        return None

    db = tmp_path / "t.db"
    clips = sc.collect_poem_clips(
        board, None, db_path=db, video_id=4, visual_mode="ai_first", ai_fn=fake_ai,
        search_fn=lambda q, c, api_key=None, cache_dir=None, sleep=None: [cand(5)],
        download_fn=lambda ch, c, cache_dir=None, sleep=None: f, progress=msgs.append)
    assert [c.provider for c in clips] == ["Gemini AI", "Pixabay"]
    assert any("AI image clip" in m for m in msgs) and not any("Veo" in m for m in msgs)
    assert [a["asset_type"] for a in led.list_assets(db, video_id=4)] == ["image", "clip"]
