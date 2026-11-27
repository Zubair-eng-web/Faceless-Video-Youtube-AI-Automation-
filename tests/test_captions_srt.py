import pytest

from app.services import captions_srt as cs
from app.services import youtube as yt


def test_time_format():
    assert cs.fmt_srt_time(0) == "00:00:00,000"
    assert cs.fmt_srt_time(3661.5) == "01:01:01,500"
    assert cs.fmt_srt_time(-1) == "00:00:00,000"


def test_lang_codes():
    assert cs.lang_code("Urdu") == "ur" and cs.lang_code("Hindi") == "hi"
    assert cs.lang_code("en-US") == "en-us" and cs.lang_code("") == "en"


def test_cues_split_on_sentence_pause_and_length():
    words = [("Hello", 0, 0.4), ("world.", 0.4, 0.9), ("Next", 1.0, 1.3), ("one", 1.3, 1.6),
             ("after", 5.0, 5.3), ("gap", 5.3, 5.6)]
    cues = cs.cues_from_words(words)
    assert [c[2] for c in cues] == ["Hello world.", "Next one", "after gap"]
    long = [(f"word{i}", i * 0.2, i * 0.2 + 0.2) for i in range(30)]
    assert all(len(c[2]) <= 42 for c in cs.cues_from_words(long))


def test_build_srt_no_overlap_min_length():
    srt = cs.build_srt([(0, 0.05, "a"), (0.02, 1.0, "b")])
    assert "1\n00:00:00,000 --> 00:00:00,300\na" in srt
    assert "2\n00:00:00,300 --> 00:00:01,000\nb" in srt


def test_write_srt_empty_raises(tmp_path):
    with pytest.raises(cs.CaptionError):
        cs.write_srt([], tmp_path / "x.srt")
    out = cs.write_srt([(0, 1, "hi")], tmp_path / "sub" / "x.srt")
    assert out.read_text(encoding="utf-8").startswith("1\n")


class _Exec:
    def __init__(self, r): self.r = r
    def execute(self): return self.r


class _Caps:
    def __init__(self): self.calls = []
    def insert(self, **kw):
        self.calls.append(kw)
        return _Exec({"id": "cap123"})


class _Svc:
    def __init__(self): self.c = _Caps()
    def captions(self): return self.c


def test_upload_caption_body(tmp_path):
    f = cs.write_srt([(0, 1, "hi")], tmp_path / "a.srt")
    svc = _Svc()
    cid = cs.upload_caption(svc, "vid1", f, "Urdu", media_cls=lambda path, mimetype: ("media", path))
    call = svc.c.calls[0]
    assert cid == "cap123" and call["part"] == "snippet"
    assert call["body"]["snippet"] == {"videoId": "vid1", "language": "ur", "name": "Urdu", "isDraft": False}


def test_upload_missing_file(tmp_path):
    with pytest.raises(cs.CaptionError):
        cs.upload_caption(_Svc(), "v", tmp_path / "none.srt", "en")


def test_scope_added_and_checked(tmp_path):
    assert yt.SCOPE_FORCE_SSL in yt.SCOPES
    tok = yt.token_path(5, tmp_path)
    tok.write_text('{"scopes": ["https://www.googleapis.com/auth/youtube.upload"]}', encoding="utf-8")
    assert cs.has_caption_scope(5, tmp_path) is False
    tok.write_text('{"scopes": ["%s"]}' % yt.SCOPE_FORCE_SSL, encoding="utf-8")
    assert cs.has_caption_scope(5, tmp_path) is True
