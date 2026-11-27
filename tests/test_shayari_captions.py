from pathlib import Path

import pytest

from app.services import fonts as fonts_mod
from app.services import shayari_captions as cap
from app.services import shayari_core as core
from app.services import shayari_text as st
from app.services import tts
from app.services.tts import WordTiming

OWN = {"type": "original", "confirmed_original": True, "poet": "Ghalib"}
TEXT = "one two three four five\nsix seven eight nine ten\n\nalpha beta gamma\ndelta"
URDU = "\u062f\u0644 \u06c1\u06cc \u062a\u0648 \u06c1\u06d2\n\u062f\u0631\u062f \u0633\u06d2 \u0628\u06be\u0631 \u0646\u06c1 \u0622\u0626\u06d2"


def poem_of(text=TEXT, language="English", rights=OWN):
    return st.build_poem(text, language=language, rights=rights)


def voiceover():
    words = [WordTiming(text="w%d" % i, start=0.4 * i, end=0.4 * i + 0.3) for i in range(10)]
    return tts.Voiceover(path="v.mp3", voice="x", duration=10.0, scenes=[
        tts.SceneAudio(number=1, path="a", start_offset=0.0, duration=6.0, words=words),
        tts.SceneAudio(number=2, path="b", start_offset=6.0, duration=4.0, words=[])])


def dialogues(ass):
    return [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]


def test_choose_font(monkeypatch):
    monkeypatch.setattr(fonts_mod, "installed_families", lambda d: {"Noto Nastaliq Urdu"})
    assert cap.choose_font("Urdu") == "Noto Nastaliq Urdu"
    monkeypatch.setattr(fonts_mod, "installed_families", lambda d: set())
    assert cap.choose_font("Urdu") == "Noto Naskh Arabic"
    assert cap.choose_font("English") == "Arial"
    monkeypatch.setattr(fonts_mod, "installed_families", lambda d: {"Noto Naskh Arabic"})
    assert cap.choose_font("Sindhi") == "Noto Naskh Arabic"


def test_wrap_line():
    assert cap.wrap_line("aa bb cc dd", 5) == ["aa bb", "cc dd"]
    assert cap.wrap_line("verylongword", 4) == ["verylongword"]


def test_plan_layout_shrinks_for_long_text():
    short = cap.plan_layout(poem_of("a b\nc d"), "Arial", 1080)
    assert short["size"] == 72
    long_line = " ".join(["word"] * 40)
    poem = {"units": [{"index": 1, "lines": [long_line] * 3, "text": "", "word_count": 120}]}
    assert cap.plan_layout(poem, "Arial", 1080)["size"] == cap.MIN_SIZE


def test_line_start_times_with_words():
    words = [WordTiming(text="w", start=0.4 * i, end=0.4 * i + 0.3) for i in range(10)]
    starts = cap.line_start_times(["a b c d e", "f g h i j"], 0.0, 5.95, words)
    assert starts[0] == 0.0 and abs(starts[1] - 1.75) < 1e-6


def test_line_start_times_without_words_and_cap():
    starts = cap.line_start_times(["a b c", "d"], 6.0, 9.95, [])
    assert starts[0] == 6.0 and starts[0] < starts[1] <= 9.95 - 0.6 + 1e-6


def test_build_poem_ass_structure():
    ass = cap.build_poem_ass(poem_of(), voiceover(), family="Arial")
    assert ass.startswith("[Script Info]") and "Style: Verse,Arial,72" in ass and "WrapStyle: 2" in ass
    d = dialogues(ass)
    assert sum(1 for x in d if ",Verse," in x) == 4 and sum(1 for x in d if ",Credit," in x) == 1
    second = next(x for x in d if "six seven eight" in x)
    assert second.startswith("Dialogue: 0,0:00:01.75,")
    assert "\\an5" in second and "\\fad(350,350)" in second and "SIX" not in second
    delta = next(x for x in d if "delta" in x)
    alpha = next(x for x in d if "alpha" in x)
    assert delta.split(",")[1] > alpha.split(",")[1]
    assert "\u2014 Ghalib" in ass


def test_build_poem_ass_no_credit_and_escape():
    ass = cap.build_poem_ass(poem_of(), voiceover(), family="Arial", credit="")
    assert ",Credit," not in "\n".join(dialogues(ass))
    poem = poem_of("a {b} c\\d\ne f")
    ass2 = cap.build_poem_ass(poem, voiceover().model_copy(update={"scenes": voiceover().scenes[:1]}),
                              family="Arial", credit="")
    assert "a (b) cd" in ass2


def test_build_poem_ass_urdu_keeps_text():
    poem = poem_of(URDU, language="Urdu")
    vo = voiceover().model_copy(update={"scenes": voiceover().scenes[:1]})
    ass = cap.build_poem_ass(poem, vo, family="Noto Naskh Arabic", credit="")
    assert "\u062f\u0644 \u06c1\u06cc" in ass and "Style: Verse,Noto Naskh Arabic" in ass


def test_missing_scene_raises():
    vo = voiceover().model_copy(update={"scenes": voiceover().scenes[:1]})
    with pytest.raises(core.ShayariError):
        cap.build_poem_ass(poem_of(), vo, family="Arial")


def test_render_runner_writes_captions_only_for_cwd_call(tmp_path):
    calls = []
    runner = cap.make_render_runner("ASSDATA", inner=lambda args, cwd=None: calls.append((args, cwd)))
    runner(["seg"])
    assert not (tmp_path / "captions.ass").exists()
    runner(["final"], cwd=tmp_path)
    assert (tmp_path / "captions.ass").read_text(encoding="utf-8") == "ASSDATA"
    assert [c[0] for c in calls] == [["seg"], ["final"]]


def test_render_poem_video_uses_old_renderer(tmp_path):
    captured = {}

    def fake_render(board, clips, vo, out_dir, **kw):
        captured.update(kw)
        kw["runner"](["ffmpeg"], cwd=out_dir)
        return Path(out_dir) / "video.mp4"

    out = cap.render_poem_video(None, [], voiceover(), poem_of(), tmp_path, runner=lambda a, cwd=None: None,
                                render_fn=fake_render, fonts_dir=tmp_path)
    assert out.name == "video.mp4"
    assert (tmp_path / "captions.ass").read_text(encoding="utf-8").startswith("[Script Info]")
    assert (tmp_path / "shayari_captions.ass").is_file()
    assert captured["sfx"] is False and captured["music_dir"] == tmp_path / "_no_music"
    assert captured["transition"] == 0.8
