import pytest

from dashboard import news_panel as np_


def test_lines_roundtrip():
    lines = [{"speaker": "h", "text": "Hello there"}, {"speaker": "g", "text": "Hi: friend"}]
    parsed = np_.parse_lines(np_.lines_to_text(lines), ["h", "g"])
    assert [(l["speaker"], l["text"]) for l in parsed] == [("h", "Hello there"), ("g", "Hi: friend")]


def test_parse_lines_errors():
    with pytest.raises(ValueError):
        np_.parse_lines("x: hello", ["h"])
    with pytest.raises(ValueError):
        np_.parse_lines("no colon here", ["h"])


def test_merge_keeps_source_when_speaker_same():
    old = [{"speaker": "h", "text": "a", "source_ids": ["s1"], "is_claim": True}]
    new = np_.merge_lines(old, "h: changed text\ng: new line", ["h", "g"])
    assert new[0]["source_ids"] == ["s1"] and new[0]["is_claim"] is True
    assert new[1]["source_ids"] == [] and new[1]["is_claim"] is False


def test_parse_sources():
    txt = "Report A\nhttps://a.com\nFact one.\nFact two.\n---\nReport B\nOnly text here"
    out = np_.parse_sources(txt)
    assert out[0] == {"title": "Report A", "url": "https://a.com", "text": "Fact one. Fact two."}
    assert out[1]["url"] == "" and out[1]["text"] == "Only text here"
    assert np_.parse_sources("") == []