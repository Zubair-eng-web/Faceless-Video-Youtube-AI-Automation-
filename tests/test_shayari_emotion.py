import pytest

from app.services import shayari_core as core
from app.services import shayari_emotion as emo
from app.services import shayari_ledger as led
from app.services import shayari_text as st

OWN = {"type": "original", "confirmed_original": True, "poet": "Me"}
SINDHI = "\u06aa\u064a\u0626\u0646 \u067f\u0648 \u0686\u0648\u0627\u0646"
TEXT = "the moon is a lonely place\nit hides my tears\n\nI will rise again\nwith courage"


def poem2():
    return st.build_poem(TEXT, rights=OWN)


class FakeClient:
    model = "fake-model"

    def __init__(self, draft=None, error=None):
        self.draft, self.error, self.calls = draft, error, []

    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.calls.append(prompt)
        if self.error:
            raise self.error
        return self.draft


def draft(units=None, melodic=False):
    if units is None:
        units = [emo.UnitDraft(index=1, emotion="Grief", intensity=15, meaning="The moon hides tears.",
                               imagery=["moon", "night sky", "moon"]),
                 emo.UnitDraft(index=2, emotion="hope", intensity=7, meaning="Rising again.",
                               imagery=["sunrise"])]
    return emo.AnalysisDraft(overall_emotion="sad", secondary_emotions=["sad", "hope", "weird"],
                             theme="loneliness", summary="A lonely night, then hope.", intensity=6,
                             melodic_suitable=melodic, cautions=["one unclear word"], units=units)


def test_normalize_emotion():
    assert emo.normalize_emotion("Sad") == "sad"
    assert emo.normalize_emotion("grief") == "sad"
    assert emo.normalize_emotion("nonsense") == "neutral"
    assert emo.normalize_emotion(None) == "neutral"


def test_build_prompt_has_units_and_emotions():
    p = emo.build_prompt(poem2())
    assert "[1]" in p and "[2]" in p and "heartbreak" in p and "lonely place" in p


def test_analyze_success_uses_one_request():
    client = FakeClient(draft(melodic=True))
    a = emo.analyze_poem(poem2(), client)
    assert len(client.calls) == 1
    assert a["source"] == "gemini" and a["model"] == "fake-model"
    assert a["overall_emotion"] == "sad" and a["music_mood"] == "calm"
    assert [u["emotion"] for u in a["units"]] == ["sad", "motivational"]
    assert a["units"][0]["intensity"] == 10
    assert a["units"][0]["imagery"] == ["moon", "night sky"]
    assert a["secondary_emotions"] == ["motivational", "neutral"]
    assert a["delivery_recommended"] == "melodic" and a["delivery"] == "spoken" and a["delivery_note"]


def test_missing_unit_filled_from_overall():
    d = draft(units=[emo.UnitDraft(index=1, emotion="sad", intensity=5, meaning="x", imagery=["a"])])
    a = emo.analyze_poem(poem2(), FakeClient(d))
    assert a["units"][1]["filled"] is True and a["units"][1]["emotion"] == "sad"
    assert any("Gemini ne units" in c for c in a["cautions"])


def test_gemini_failure_uses_fallback():
    a = emo.analyze_poem(poem2(), FakeClient(error=RuntimeError("quota")))
    assert a["source"] == "fallback" and a["delivery"] == "spoken"
    assert "Gemini tajziya nahi ho saka" in a["cautions"][0]


def test_no_fallback_raises():
    with pytest.raises(core.ShayariError):
        emo.analyze_poem(poem2(), FakeClient(error=RuntimeError("quota")), use_fallback_on_error=False)


def test_rights_missing_blocks_before_request():
    poem = st.build_poem(TEXT)
    client = FakeClient(draft())
    with pytest.raises(core.ShayariError):
        emo.analyze_poem(poem, client)
    assert client.calls == []


def test_sindhi_caution_added():
    poem = st.build_poem(SINDHI, rights=OWN)
    d = emo.AnalysisDraft(overall_emotion="sad", secondary_emotions=[], theme="t", summary="s", intensity=5,
                          melodic_suitable=False, cautions=[],
                          units=[emo.UnitDraft(index=1, emotion="sad", intensity=5, meaning="m", imagery=["a"])])
    a = emo.analyze_poem(poem, FakeClient(d))
    assert any("Sindhi" in c for c in a["cautions"])


def test_fallback_keywords():
    poem = st.build_poem("my love for you\nyour eyes my love", rights=OWN)
    a = emo.fallback_analysis(poem)
    assert a["overall_emotion"] == "romantic" and a["units"][0]["emotion"] == "romantic"
    neutral = emo.fallback_analysis(st.build_poem("zzz qqq www\nxxx yyy", rights=OWN))
    assert neutral["overall_emotion"] == "neutral"


def test_apply_overrides():
    a = emo.analyze_poem(poem2(), FakeClient(draft()))
    b = emo.apply_overrides(a, {"overall_emotion": "joyful", "units": {"2": {"emotion": "sad", "intensity": 9}}})
    assert b["overall_emotion"] == "joyful" and b["music_mood"] == "upbeat"
    assert b["units"][1]["emotion"] == "sad" and b["units"][1]["intensity"] == 9
    assert b["source"].endswith("+manual") and a["overall_emotion"] == "sad"
    with pytest.raises(ValueError):
        emo.apply_overrides(a, {"overall_emotion": "weird"})
    with pytest.raises(ValueError):
        emo.apply_overrides(a, {"delivery": "melodic"})
    with pytest.raises(ValueError):
        emo.apply_overrides(a, {"units": {"9": {"emotion": "sad"}}})


def test_save_load_and_ledger(tmp_path):
    db = tmp_path / "t.db"
    run = tmp_path / "run"
    emo.analyze_poem(poem2(), FakeClient(draft()), run_dir=run, db_path=db, video_id=3)
    assert emo.load_analysis(run)["overall_emotion"] == "sad"
    assert (run / "shayari_analysis.json").is_file()
    items = led.list_assets(db, video_id=3)
    assert items[0]["asset_type"] == "text" and items[0]["model"] == "fake-model"


def test_unit_info_defaults():
    assert emo.unit_info(None, 4)["emotion"] == "neutral"
    assert emo.unit_info({"overall_emotion": "sad", "intensity": 7, "units": []}, 1)["intensity"] == 7
