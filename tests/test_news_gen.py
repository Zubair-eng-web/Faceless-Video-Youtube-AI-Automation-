import pytest

from app.services import news_core as nc
from app.services import news_gen as ng


class FakeClient:
    def __init__(self, outs):
        self.outs = list(outs)
        self.prompts = []

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.prompts.append(prompt)
        return self.outs.pop(0)


def gs(**kw):
    base = ng.GenScript(
        title="T",
        speakers=[ng.GenSpeaker(id="h", name="Aria Vale", role="host", title="Host"),
                  ng.GenSpeaker(id="g", name="Dr Imaginary", role="guest")],
        lines=[ng.GenLine(speaker="h", text="Hello and welcome."),
               ng.GenLine(speaker="g", text="Thanks for having me.")],
        ticker=["x", " "])
    return base.model_copy(update=kw)


def test_fictional_ok_assigns_voices():
    s = ng.generate_script(FakeClient([gs()]), "A fictional story", fmt="talk_show")
    assert s.mode == "fictional" and all(sp.voice for sp in s.speakers)
    assert s.ticker == ["x"]
    assert nc.validate(s) == []


def test_real_person_retries_with_fixes():
    bad = gs(speakers=[ng.GenSpeaker(id="h", name="Real Guy", is_real_person=True),
                       ng.GenSpeaker(id="g", name="B", role="guest")])
    c = FakeClient([bad, gs()])
    s = ng.generate_script(c, "topic", fmt="talk_show")
    assert len(c.prompts) == 2 and "Fix these problems" in c.prompts[1]
    assert nc.validate(s) == []


def test_real_person_both_times_raises():
    bad = gs(speakers=[ng.GenSpeaker(id="h", name="Real Guy", is_real_person=True),
                       ng.GenSpeaker(id="g", name="B", role="guest")])
    with pytest.raises(nc.NewsScriptError):
        ng.generate_script(FakeClient([bad, bad]), "topic", fmt="talk_show")


def test_factual_needs_sources_with_text():
    with pytest.raises(nc.NewsScriptError):
        ng.generate_script(FakeClient([gs()]), "t", mode="factual")
    with pytest.raises(nc.NewsScriptError):
        ng.generate_script(FakeClient([gs()]), "t", mode="factual", sources=[{"title": "R", "text": ""}])


def test_factual_sources_come_from_input_and_unknown_dropped():
    out = gs(lines=[ng.GenLine(speaker="h", text="Fact one.", source_ids=["s1", "zzz"]),
                    ng.GenLine(speaker="g", text="Okay.")])
    src = [{"title": "Report", "url": "https://e.com", "text": "Fact A happened."}]
    s = ng.generate_script(FakeClient([out]), "t", mode="factual", sources=src)
    assert [x.id for x in s.sources] == ["s1"] and s.sources[0].url == "https://e.com"
    assert s.lines[0].source_ids == ["s1"] and s.lines[0].is_claim is True


def test_bad_inputs():
    with pytest.raises(nc.NewsScriptError):
        ng.generate_script(FakeClient([]), "  ")
    with pytest.raises(nc.NewsScriptError):
        ng.generate_script(FakeClient([]), "t", language="Klingon")
    with pytest.raises(nc.NewsScriptError):
        ng.generate_script(FakeClient([]), "t", fmt="radio")