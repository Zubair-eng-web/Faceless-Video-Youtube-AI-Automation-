import pytest

from app.services import shayari_core as core
from app.services import shayari_draft as sd

DRAFT = [
    "Barasti boondon mein teri yaad hai",
    "Dil mein utarti hui ek fariyaad hai",
    "Khali kamre mein teri khushboo hai",
    "Sawan ki rutt mein ye kaisi yaad hai",
    "Aansuon mein ghuli teri tasveer hai",
    "Barish mein chupi meri barbaad hai",
]


class FakeClient:
    def __init__(self, lines):
        self.out = sd.DraftOut(title="T", lines=list(lines))
        self.calls = []

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.calls.append(prompt)
        return self.out


def test_radeef_is_shortest_shared_tail_and_qafiya_covers_all():
    r = sd.analyze_rhyme("\n".join(DRAFT))
    assert r["radeef"] == "hai"
    assert r["qafiya_ending"] == "aad"
    assert r["issues"] == [] and r["ok"] is True


def test_script_warning_helper():
    assert sd.script_warning("Urdu", "yaad hai dil mein") is not None
    assert sd.script_warning("Urdu", "\u06cc\u0627\u062f \u06c1\u06d2") is None
    assert sd.script_warning("English", "\u06cc\u0627\u062f \u06c1\u06d2") is not None
    assert sd.script_warning("English", "hello world") is None
    assert sd.script_warning("Urdu", "123 !!") is None


def test_generate_draft_roman_urdu_warns_but_no_false_radeef_warning(monkeypatch):
    monkeypatch.setattr(core, "enabled", lambda: True)
    c = FakeClient(DRAFT)
    d = sd.generate_draft("barish", "Urdu", 3, radeef="hai", client=c)
    assert any("Roman Urdu" in w for w in d["warnings"])
    assert not any("Maangi hui radeef" in w for w in d["warnings"])
    assert "never Roman" in c.calls[0]