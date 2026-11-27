import json

import pytest

from app.services import news_core as nc
from app.services import news_render as nr
from app.services import news_voice as nv
from tests import news_fakes as nf


def test_voice_timeline_and_files(tmp_path):
    s = nc.assign_voices(nf.make_script())
    d = nf.deps()
    out = nv.generate_voice(s, tmp_path, synth=d["synth"], duration_fn=d["duration_fn"],
                            concat_fn=d["concat_fn"], trim_fn=d["trim_fn"], sleep=d["sleep"])
    tl = out["timeline"]
    assert len(tl) == 4 and out["duration"] == 8.0
    for a, b in zip(tl, tl[1:]):
        assert b["start"] == a["end"]
    assert (tmp_path / "voice.mp3").is_file() and (tmp_path / "voice_report.json").is_file()
    assert len(set(out["voices"].values())) == 2
    assert json.loads((tmp_path / "voice_report.json").read_text())["duration"] == 8.0


def test_voice_rejects_invalid_script(tmp_path):
    s = nf.make_script()
    s.speakers[0].is_real_person = True
    with pytest.raises(nc.NewsScriptError):
        nv.generate_voice(s, tmp_path)


def test_render_builds_overlay_and_commands(tmp_path):
    s = nc.assign_voices(nf.make_script())
    d = nf.deps()
    voice = nv.generate_voice(s, tmp_path, synth=d["synth"], duration_fn=d["duration_fn"],
                              concat_fn=d["concat_fn"], trim_fn=d["trim_fn"], sleep=d["sleep"])
    cmds = []

    def run(cmd, cwd=None, capture_output=True, text=True):
        cmds.append(cmd)
        return nf.fake_run(cmd, cwd=cwd)
    video, thumb = nr.render_news(s, voice, tmp_path, run=run)
    ass = (tmp_path / "overlay.ass").read_text(encoding="utf-8")
    assert "Style: Cap," in ass and ",Cap,,0,0,0,," in ass and "FICTIONAL" in ass
    assert "ass=overlay.ass" in cmds[0] and video.is_file() and thumb.is_file()


def test_render_failure_raises(tmp_path):
    from types import SimpleNamespace as NS
    s = nc.assign_voices(nf.make_script())
    voice = {"path": str(tmp_path / "v.mp3"), "duration": 8.0,
             "timeline": nc.timeline(s)}
    with pytest.raises(nr.RenderError):
        nr.render_news(s, voice, tmp_path, run=lambda *a, **k: NS(returncode=1, stderr="boom"))


def test_build_ass_default_unchanged():
    ass = nc.build_ass(nf.make_script())
    assert "Style: Cap," not in ass