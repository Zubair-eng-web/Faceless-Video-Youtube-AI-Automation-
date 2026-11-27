from app.services import shayari_sindhi_letters as sl
from app.services import shayari_text as text_mod

GOOD = "\u06aa\u064a\u0626\u0646 \u0622\u0647\u064a\u0648\u061f \u0627\u0684 \u068f\u0627\u068d\u0648"
RIGHTS = {"type": "original", "confirmed_original": True}


def test_clean_sindhi_has_no_warning():
    assert sl.check_warnings(GOOD) == []


def test_urdu_letters_are_flagged_with_hint():
    w = sl.check_warnings("\u0627\u06cc\u06a9 \u0679")
    assert any("U+06CC" in x and "\u064a" in x for x in w)
    assert any("U+0679" in x for x in w)


def test_text_is_never_changed_by_the_check():
    poem = text_mod.build_poem("\u0627\u06cc\u06a9 \u0679\u0627\u0646\u06af", "Sindhi", RIGHTS)
    assert "\u06cc" in poem["text"]
    assert any("U+06CC" in w for w in poem["warnings"])