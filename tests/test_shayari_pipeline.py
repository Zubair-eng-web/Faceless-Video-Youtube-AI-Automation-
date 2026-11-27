from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from app.agents.seo_agent import SEOPack
from app.pipeline import PipelineError
from app.services import shayari_pipeline as sp
from app.services.quality import QualityReport

TEXT = "The night is quiet and slow\nMy heart is soft and low\n\nThe moon is far away\nI wait for you to stay"
RIGHTS = {"type": "original", "confirmed_original": True}


def _voice(duration=8.0):
    def fn(poem, analysis, out_dir, **kw):
        scenes = [NS(number=u["index"], duration=4.0, start_offset=i * 4.0, words=[]) for i, u in enumerate(poem["units"])]
        return NS(duration=duration, scenes=scenes, words=[])
    return fn


def _fakes(tmp_path):
    def music(poem, analysis, out_dir, **kw):
        out_dir.mkdir(parents=True, exist_ok=True)
        f = out_dir / "m.wav"
        f.write_bytes(b"w")
        return {"files": {"audio": str(f)}}

    def render(board, clips, vo, poem, out_dir, **kw):
        v = out_dir / "video.mp4"
        v.write_bytes(b"v")
        return v

    def frame(video, at, out):
        Path(out).write_bytes(b"f")
        return Path(out)

    def thumb(f, text, out, font_path=None, size=None):
        Path(out).write_bytes(b"t")
        return Path(out)

    return dict(
        analyze_fn=lambda poem, client=None, **kw: {"overall_emotion": "sad", "intensity": 5, "units": []},
        voice_fn=_voice(), music_fn=music, clips_fn=lambda board, http, **kw: [], render_fn=render,
        seo_fn=lambda poem, analysis, client=None: SEOPack(title="T", description="d", hashtags=["#Shorts"],
                                                           tags=["a"], thumbnail_text="X"),
        frame_fn=frame, thumb_fn=thumb, check_fn=lambda *a, **k: QualityReport(),
        similarity_fn=lambda run_dir, **k: {"ok": True, "blocking": [], "warnings": []})


@pytest.fixture(autouse=True)
def flag(monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "true")


def test_full_run_with_fakes(tmp_path):
    r = sp.run_shayari_pipeline(TEXT, rights=RIGHTS, out_root=tmp_path / "runs", progress=lambda m: None,
                                **_fakes(tmp_path))
    run = Path(r.run_dir)
    assert r.status == "ready"
    assert Path(r.video_path).exists() and Path(r.thumbnail_path).exists()
    for name in ("shayari_poem.json", "storyboard.json", "shayari_scenes.json", "seo.json", "result.json"):
        assert (run / name).exists(), name
    assert (run / "music" / "shayari_music.wav").exists()


def test_missing_rights_fails_at_poem_step(tmp_path):
    with pytest.raises(PipelineError) as e:
        sp.run_shayari_pipeline(TEXT, rights={}, out_root=tmp_path / "runs", progress=lambda m: None,
                                **_fakes(tmp_path))
    assert e.value.step == "poem"


def test_too_long_voiceover_rejected(tmp_path):
    f = _fakes(tmp_path)
    f["voice_fn"] = _voice(120.0)
    with pytest.raises(PipelineError):
        sp.run_shayari_pipeline(TEXT, rights=RIGHTS, out_root=tmp_path / "runs", progress=lambda m: None, **f)


def test_similarity_problem_means_needs_review(tmp_path):
    f = _fakes(tmp_path)
    f["similarity_fn"] = lambda run_dir, **k: {"ok": False, "blocking": ["x"], "warnings": []}
    r = sp.run_shayari_pipeline(TEXT, rights=RIGHTS, out_root=tmp_path / "runs", progress=lambda m: None, **f)
    assert r.status == "needs_review"