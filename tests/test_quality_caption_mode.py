"""check_video: words mode vs verse mode (Shayari) ke caption checks."""
from types import SimpleNamespace as NS

from app.services.quality import check_video

ASS_HEAD = "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
LINE = "Dialogue: 0,0:00:0{a}.00,0:00:0{b}.00,Default,,0,0,0,,text\n"


def _run(tmp_path, n_lines, mode):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x" * 100)
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"x")
    ass = tmp_path / "c.ass"
    ass.write_text(ASS_HEAD + "".join(LINE.format(a=i, b=i + 1) for i in range(n_lines)), encoding="utf-8")
    vo = NS(duration=5.0, scenes=[NS(number=1, duration=5.0)], words=[NS(text="a"), NS(text="b"), NS(text="c")])
    board = NS(scenes=[NS(number=1, duration=5.0)])
    clips = [NS(scene_number=1, path=str(clip), duration=6.0)]
    probe = lambda p: {"width": 1080, "height": 1920, "duration": 5.0, "has_audio": True}
    return check_video(video, vo, board, clips, ass, probe=probe, analyze=lambda p: "",
                       **({"caption_mode": mode} if mode else {}))


def _codes(report):
    return [i.code for i in report.errors]


def test_words_mode_default_flags_count_mismatch(tmp_path):
    assert "caption_count" in _codes(_run(tmp_path, 2, None))


def test_verse_mode_accepts_fewer_lines(tmp_path):
    assert "caption_count" not in _codes(_run(tmp_path, 2, "verse"))


def test_verse_mode_empty_captions_error(tmp_path):
    assert "caption_count" in _codes(_run(tmp_path, 0, "verse"))