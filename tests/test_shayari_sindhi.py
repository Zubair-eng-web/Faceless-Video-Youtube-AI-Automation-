import pytest

from app.services import shayari_captions as cap
from app.services import shayari_core as core
from app.services import shayari_text as text_mod
from app.services import shayari_voice as voice_mod

SINDHI = "\u06aa\u064a\u0680\u0648 \u0633\u0647\u0646\u0648 \u068f\u064a\u0647\u0647 \u0622\u0647\u064a \u06c1 \u0684\u0627\u0646 \u0680\u0627\u0646"
RIGHTS = {"type": "original", "confirmed_original": True}


def test_sindhi_letters_detected():
    assert text_mod.detect_language(SINDHI)["language"] == "Sindhi"


def test_sindhi_poem_builds_with_voice_warning():
    poem = text_mod.build_poem(SINDHI, "Sindhi", RIGHTS)
    assert poem["language"] == "Sindhi"
    assert any("Sindhi" in w for w in poem["warnings"])


def test_sindhi_font_choice_is_a_string():
    assert isinstance(cap.choose_font("Sindhi"), str)


def test_sindhi_tts_without_voice_gives_clear_error():
    with pytest.raises(core.ShayariError):
        voice_mod.choose_voice("Sindhi")