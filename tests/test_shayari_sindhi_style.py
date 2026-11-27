from pathlib import Path

from app.services import shayari_sindhi as sd
from app.services import shayari_text as text_mod

A, B, C, D = "\u06aa\u064a\u0626\u0646", "\u0622\u0647\u064a\u0648", "\u0627\u0684", "\u0645\u0648\u0633\u0645"
TEXT = "%s %s\n%s %s\n\n%s %s\n%s %s" % (A, B, C, D, D, A, B, C)
RIGHTS = {"type": "original", "confirmed_original": True}
ANALYSIS = {"overall_emotion": "sad", "intensity": 5, "units": []}


def _poem():
    return text_mod.build_poem(TEXT, "Sindhi", RIGHTS)


class FakeClient:
    def generate_json(self, prompt, model, system=None, temperature=0.3):
        return sd.PlanDraft(units=[sd.UnitProsody(index=1, pace="slow", pitch_shape="low then rise",
                                                  emphasis=["ZZZ", D, D], pause_after=9.0, delivery_note="soft")])


class BrokenClient:
    def generate_json(self, *a, **k):
        raise RuntimeError("down")


def test_plan_filters_emphasis_clamps_pause_and_fills_missing_unit():
    plan = sd.make_plan(_poem(), ANALYSIS, FakeClient())
    u1, u2 = plan["units"]
    assert u1["emphasis"] == [D] and u1["pause_after"] == sd.PAUSE_MAX
    assert u2["source"] == "profile" and u2["pause_after"] > 0


def test_plan_falls_back_when_gemini_fails(tmp_path):
    plan = sd.make_plan(_poem(), ANALYSIS, BrokenClient(), run_dir=tmp_path)
    assert "warning" in plan and (tmp_path / sd.PLAN_FILE).exists()


def test_prompt_keeps_original_text_and_forbids_singing():
    poem = _poem()
    plan = sd.make_plan(poem, ANALYSIS, BrokenClient())
    prompt = sd.build_tts_prompt(poem["units"][0], plan["units"][0], sd.load_profile(), rules={})
    assert poem["units"][0]["lines"][0] in prompt
    assert "NOT singing" in prompt and "Sindhi" in prompt


def test_dictionary_spelling_is_applied_only_to_spoken_text():
    poem = _poem()
    spoken = sd.spoken_text(poem["units"][0], {C: "XX"})
    assert "XX" in spoken and C in poem["units"][0]["text"]


def test_voiceover_builds_and_caches(tmp_path):
    calls = []

    def synth(prompt, voice):
        calls.append(voice)
        return b"\x00\x00" * 2400

    def mp3(src, dst):
        Path(dst).write_bytes(b"m")

    kw = dict(plan=sd.make_plan(_poem(), ANALYSIS, BrokenClient()), synth_fn=synth, duration_fn=lambda p: 2.0,
              concat_fn=lambda files, out: Path(out).write_bytes(b"x"),
              silence_fn=lambda sec, path: Path(path).write_bytes(b"s"), convert_fn=mp3, gender="male")
    vo = sd.build_sindhi_voiceover(_poem(), ANALYSIS, tmp_path, **kw)
    assert len(vo.scenes) == 2 and calls == ["Umbriel", "Umbriel"]
    sd.build_sindhi_voiceover(_poem(), ANALYSIS, tmp_path, **kw)
    assert len(calls) == 2  # cache se, dobara request nahi