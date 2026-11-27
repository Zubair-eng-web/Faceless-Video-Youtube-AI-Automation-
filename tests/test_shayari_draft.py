import pytest

from app.services import shayari_core as core
from app.services import shayari_draft as sd

ROMAN = ["pyaar ka rang bahaar hai", "dil ko tera intezaar hai",
         "chand raat ka ek khayal", "har ghadi yeh be-qaraar hai"]


class FakeClient:
    def __init__(self, title="T", lines=None):
        self.out = sd.DraftOut(title=title, lines=list(ROMAN if lines is None else lines))
        self.calls = []

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.calls.append(prompt)
        return self.out


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(core, "enabled", lambda: True)


def test_rhyme_ghazal_ok():
    r = sd.analyze_rhyme("\n".join(ROMAN))
    assert r["lines_checked"] == 3
    assert r["radeef"] == "hai" and r["qafiya_ending"] == "aar"
    assert r["issues"] == [] and r["balance"] == [] and r["ok"] is True


def test_rhyme_all_mode_flags_middle_line():
    r = sd.analyze_rhyme("\n".join(ROMAN), "all")
    assert [i["line"] for i in r["issues"]] == [3]
    assert r["ok"] is False


def test_rhyme_ghazal_flags_bad_checked_line():
    lines = ROMAN[:3] + ["har ghadi yeh be-qaraar hota"]
    r = sd.analyze_rhyme("\n".join(lines))
    assert [i["line"] for i in r["issues"]] == [4]
    assert r["radeef"] == "hai" and r["qafiya_ending"] == "aar"


def test_rhyme_none_found():
    r = sd.analyze_rhyme("abc def\nghi jkl")
    assert r["radeef"] is None and r["qafiya_ending"] is None and r["ok"] is False


def test_rhyme_too_few_lines():
    r = sd.analyze_rhyme("ek line")
    assert r["ok"] is False and r["lines_checked"] == 1
    with pytest.raises(sd.DraftError):
        sd.analyze_rhyme("a b\nc d", "bogus")


def test_rhyme_urdu_with_diacritics():
    line1 = "\u062f\u0644 \u06a9\u0627 \u0628\u06c1\u064e\u0627\u0631 \u06c1\u06d2"
    line2 = "\u0645\u06cc\u0631\u0627 \u0627\u0646\u062a\u0638\u0627\u0631 \u06c1\u06d2\u06d4"
    r = sd.analyze_rhyme(line1 + "\n" + line2)
    assert r["radeef"] == "\u06c1\u06d2"
    assert r["qafiya_ending"] == "\u0627\u0631"
    assert r["ok"] is True


def test_generate_draft_ok(on):
    c = FakeClient()
    d = sd.generate_draft("spring", "English", 2, radeef="hai", client=c)
    assert len(c.calls) == 1 and "ORIGINAL" in c.calls[0] and "hai" in c.calls[0]
    assert d["origin"] == "ai_generated" and d["original_declared"] is False
    assert d["lines"] == ROMAN and d["text"] == "\n".join(ROMAN)
    assert d["rhyme"]["ok"] is True and d["warnings"] == []
    assert d["title"] == "T" and "AI draft" in d["notice"]


def test_generate_draft_validation(on):
    c = FakeClient()
    for kw in ({"topic": "  "}, {"topic": "x" * 201}, {"language": "Sindhi"},
               {"couplets": 0}, {"couplets": 9}, {"couplets": True}):
        args = dict(topic="spring", language="English", couplets=2)
        args.update(kw)
        with pytest.raises(sd.DraftError):
            sd.generate_draft(client=c, **args)
    assert c.calls == []


def test_generate_draft_disabled(monkeypatch):
    monkeypatch.setattr(core, "enabled", lambda: False)
    c = FakeClient()
    with pytest.raises(core.ShayariDisabledError):
        sd.generate_draft("spring", "English", 2, client=c)
    assert c.calls == []


def test_generate_draft_too_few_lines(on):
    with pytest.raises(sd.DraftError):
        sd.generate_draft("spring", "English", 2, client=FakeClient(lines=["one"]))


def test_generate_draft_odd_lines_warning(on):
    d = sd.generate_draft("spring", "English", 2, client=FakeClient(lines=ROMAN[:3]))
    assert len(d["warnings"]) >= 1


def test_save_and_list_drafts(on, tmp_path):
    d = sd.generate_draft("spring", "English", 2, client=FakeClient())
    p1 = sd.save_draft(d, tmp_path)
    p2 = sd.save_draft(d, tmp_path)
    assert p1 != p2 and p1.exists() and p2.exists()
    items = sd.list_drafts(tmp_path)
    assert len(items) == 2 and items[0]["title"] == "T"
    assert sd.list_drafts(tmp_path / "none") == []


def test_pronounce_preview():
    r = sd.pronounce_preview("hello world", "English")
    assert r["original"] == "hello world" and isinstance(r["spoken_text"], str)
    with pytest.raises(sd.DraftError):
        sd.pronounce_preview("  ", "English")


def test_synthesize_preview(tmp_path):
    seen = []

    def fake(text, voice, path):
        seen.append(voice)
        open(path, "wb").write(b"mp3")

    out = sd.synthesize_preview("hello", "Urdu", tmp_path / "a" / "p.mp3", synth=fake)
    assert out.exists() and seen == ["ur-PK-UzmaNeural"]
    with pytest.raises(sd.DraftError):
        sd.synthesize_preview("x" * 301, "Urdu", tmp_path / "b.mp3", synth=fake)
    with pytest.raises(sd.DraftError):
        sd.synthesize_preview("hello", "Sindhi", tmp_path / "c.mp3", synth=fake)
    with pytest.raises(sd.DraftError):
        sd.synthesize_preview("hello", "Urdu", tmp_path / "d.mp3", synth=lambda t, v, p: None)


def test_script_rhyme_command(tmp_path, capsys):
    from scripts import shayari_draft as script
    f = tmp_path / "poem.txt"
    f.write_text("\n".join(ROMAN), encoding="utf-8")
    assert script.main(["rhyme", str(f)]) == 0
    assert "Radeef: hai" in capsys.readouterr().out


def test_panel_and_tab_wiring():
    import inspect

    from dashboard import shayari_draft_panel as panel
    from dashboard import shayari_page as sp
    assert callable(panel.render_draft_tab) and callable(sp._draft_tab)
    assert "AI Draft" in inspect.getsource(sp.render)