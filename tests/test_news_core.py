import pytest

from app.services import news_core as nc


def make(**kw):
    base = dict(
        title="Kalpanik Khabarnama", format="talk_show", mode="fictional",
        language="English",
        speakers=[nc.Speaker("h", "Aria Vale", "host", "Host"),
                  nc.Speaker("g", "Dr Imaginary", "guest", "Guest")],
        lines=[nc.Line("h", "Welcome to the show tonight."),
               nc.Line("g", "Thanks for having me here today."),
               nc.Line("g", "Let us talk about invented science."),
               nc.Line("h", "Great, go on.")],
        sources=[], ticker=["Fictional headline one", "Fictional headline two"],
    )
    base.update(kw)
    return nc.NewsScript(**base)


def test_valid_fictional():
    assert nc.validate(make()) == []
    nc.assert_valid(make())


def test_real_person_blocked():
    s = make()
    s.speakers[0].is_real_person = True
    assert any("asli shakhs" in e for e in nc.validate(s))
    with pytest.raises(nc.NewsScriptError):
        nc.assert_valid(s)


def test_factual_needs_source():
    s = make(mode="factual")
    assert any("source" in e for e in nc.validate(s))


def test_factual_claim_needs_known_source():
    s = make(mode="factual", sources=[nc.Source("s1", "Report")])
    s.lines[0].is_claim = True
    assert any("claim ka source" in e for e in nc.validate(s))
    s.lines[0].source_ids = ["zzz"]
    assert any("anjaan source" in e for e in nc.validate(s))
    s.lines[0].source_ids = ["s1"]
    assert nc.validate(s) == []


def test_talk_show_needs_two_speakers():
    s = make(speakers=[nc.Speaker("h", "Aria", "host")],
             lines=[nc.Line("h", "Hello there everyone.")])
    assert any("2 speakers" in e for e in nc.validate(s))


def test_unknown_speaker_and_empty_text():
    s = make()
    s.lines.append(nc.Line("x", "Hi"))
    s.lines.append(nc.Line("h", "   "))
    errs = nc.validate(s)
    assert any("anjaan speaker" in e for e in errs)
    assert any("text khali" in e for e in errs)


def test_too_many_and_duplicate_speakers():
    sp = [nc.Speaker("a%d" % i, "N%d" % i) for i in range(6)]
    assert any("zyada" in e for e in nc.validate(make(speakers=sp, lines=[nc.Line("a0", "x y")])))
    dup = [nc.Speaker("a", "A"), nc.Speaker("a", "B")]
    assert any("dohrayi" in e for e in nc.validate(make(speakers=dup, lines=[nc.Line("a", "x y")])))


def test_assign_voices_distinct():
    s = nc.assign_voices(make())
    voices = [x.voice for x in s.speakers]
    assert all(voices) and len(set(voices)) == 2


def test_assign_voices_urdu_pool():
    s = nc.assign_voices(make(language="Urdu"))
    assert all(x.voice.startswith("ur-PK") for x in s.speakers)


def test_timeline_monotonic():
    tl = nc.timeline(make())
    assert len(tl) == 4
    for a, b in zip(tl, tl[1:]):
        assert b["start"] >= a["end"]
    assert nc.total_seconds(make()) == tl[-1]["end"]


def test_ass_has_label_lower_third_ticker():
    ass = nc.build_ass(make())
    assert "FICTIONAL" in ass
    assert "Aria Vale" in ass and "Dr Imaginary" in ass
    assert "Ticker" in ass and "\\move" in ass
    assert nc.build_ass(make(mode="factual", sources=[nc.Source("s", "R")])).count("FACTUAL") >= 1


def test_ass_lower_third_only_on_speaker_change():
    ass = nc.build_ass(make())
    assert ass.count("LowerName,,0,0,0,,Dr Imaginary") == 1
    assert ass.count("LowerName,,0,0,0,,Aria Vale") == 2


def test_ass_escapes_braces():
    s = make()
    s.speakers[0].name = "A{b}c"
    assert "A(b)c" in nc.build_ass(s)


def test_ticker_event_cap():
    s = make(ticker=["x" * 400])
    s.lines = [nc.Line("h", "word " * 20000)]
    assert nc.build_ass(s).count("Style: Ticker") == 1
    assert nc.build_ass(s).count(",Ticker,,") <= nc.TICKER_MAX_EVENTS


def test_roundtrip(tmp_path):
    s = make(mode="factual", sources=[nc.Source("s1", "Report", "https://example.com")])
    p = nc.save(s, tmp_path / "news.json")
    assert nc.to_dict(nc.load(p)) == nc.to_dict(s)