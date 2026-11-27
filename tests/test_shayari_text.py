import pytest

from app.services import shayari_core as core
from app.services import shayari_text as st

URDU = "\u062f\u0644 \u06c1\u06cc \u062a\u0648 \u06c1\u06d2\n\u062f\u0631\u062f \u0633\u06d2 \u0628\u06be\u0631 \u0646\u06c1 \u0622\u0626\u06d2 \u06a9\u06cc\u0648\u06ba"
SINDHI = "\u06aa\u064a\u0626\u0646 \u067f\u0648 \u0686\u0648\u0627\u0646"
OWN = {"type": "original", "confirmed_original": True, "poet": "Me"}


def test_detect_urdu():
    d = st.detect_language(URDU)
    assert d["language"] == "Urdu" and d["script"] == "arabic" and d["voice_ready"] is True


def test_detect_sindhi():
    d = st.detect_language(SINDHI)
    assert d["language"] == "Sindhi" and d["voice_ready"] is False


def test_detect_roman_urdu_and_english():
    assert st.detect_language("dil ka mausam hai tere bina")["language"] == "Roman Urdu"
    assert st.detect_language("the moon is a lonely place")["language"] == "English"


def test_detect_hindi_and_empty():
    assert st.detect_language("\u0926\u093f\u0932")["script"] == "devanagari"
    with pytest.raises(ValueError):
        st.detect_language("123 !!!")


def test_normalize_urdu_fixes_arabic_letters():
    assert st.normalize_text("\u0643\u0644", "Urdu") == "\u06a9\u0644"


def test_normalize_keeps_sindhi_yeh():
    assert st.normalize_text("\u064a", "Sindhi") == "\u064a"


def test_normalize_invisible_and_zwnj():
    assert st.normalize_text("a\ufeffb\u200bc", "English") == "abc"
    assert st.normalize_text("a\u200cb", "Urdu") == "a\u200cb"


def test_normalize_blank_lines():
    assert st.normalize_text("a  \r\n\r\n\r\n\r\nb", "English") == "a\n\nb"


def test_split_single_stanza_into_couplets():
    units = st.split_units("l1\nl2\nl3\nl4\nl5")
    assert [len(u["lines"]) for u in units] == [2, 2, 1]
    assert units[0]["index"] == 1 and units[0]["text"] == "l1\nl2"


def test_split_by_blank_lines():
    units = st.split_units("a\nb\n\nc\nd")
    assert [u["lines"] for u in units] == [["a", "b"], ["c", "d"]]


def test_split_long_stanza_is_chunked_in_auto():
    text = "1\n2\n3\n4\n5\n6\n\nx\ny"
    units = st.split_units(text)
    assert [len(u["lines"]) for u in units] == [2, 2, 2, 2]


def test_split_modes_and_bad_mode():
    assert len(st.split_units("a\nb\n\nc\nd", unit="line")) == 4
    assert len(st.split_units("a\nb\n\nc\nd", unit="stanza")) == 2
    with pytest.raises(ValueError):
        st.split_units("a", unit="weird")


def test_estimate_seconds():
    units = st.split_units("one two three four\nfive six seven eight")
    assert st.estimate_seconds(units) == round(8 / st.WORDS_PER_SECOND + 1 * st.PAUSE_PER_UNIT, 1)


def test_rights_missing_and_original():
    assert st.validate_rights({})["ok"] is False
    assert st.validate_rights({"type": "original"})["ok"] is False
    assert st.validate_rights(OWN)["ok"] is True


def test_rights_public_domain_rules():
    base = {"type": "public_domain", "poet": "Ghalib", "source": "Diwan edition 1841"}
    assert st.validate_rights({**base, "death_year": 1869}, today_year=2026)["ok"] is True
    assert st.validate_rights({**base, "death_year": 1984}, today_year=2026)["ok"] is False
    r = st.validate_rights({**base, "death_year": 1960}, today_year=2026)
    assert r["ok"] is True and r["warnings"]
    assert st.validate_rights({**base}, today_year=2026)["ok"] is False


def test_rights_licensed_needs_note_and_translation_warns():
    assert st.validate_rights({"type": "licensed", "poet": "X"})["ok"] is False
    r = st.validate_rights({"type": "permission", "poet": "X", "license_note": "email permission 2026",
                            "is_translation": True})
    assert r["ok"] is True and r["warnings"]


def test_build_poem_urdu():
    poem = st.build_poem(URDU, rights=OWN, title="Test")
    assert poem["language"] == "Urdu" and poem["stats"]["lines"] == 2 and len(poem["units"]) == 1
    assert poem["rights_check"]["ok"] is True
    assert st.assert_ready(poem) is poem


def test_build_poem_language_override_warns():
    poem = st.build_poem(SINDHI, language="urdu", rights=OWN)
    assert poem["language"] == "Urdu"
    assert any("Sindhi" in w for w in poem["warnings"])


def test_build_poem_sindhi_voice_warning():
    poem = st.build_poem(SINDHI, rights=OWN)
    assert poem["language"] == "Sindhi"
    assert any("Task 97" in w for w in poem["warnings"])


def test_build_poem_errors():
    with pytest.raises(ValueError):
        st.build_poem("   ")
    with pytest.raises(ValueError):
        st.build_poem("a b c\n" * 1000)
    with pytest.raises(ValueError):
        st.build_poem("\u0926\u093f\u0932")
    with pytest.raises(ValueError):
        st.build_poem("hello world poem", language="Klingon")


def test_assert_ready_blocks_without_rights():
    poem = st.build_poem("hello world\nsecond line")
    with pytest.raises(core.ShayariError):
        st.assert_ready(poem)


def test_save_and_load_poem(tmp_path):
    poem = st.build_poem(URDU, rights=OWN)
    path = st.save_poem(tmp_path / "run", poem)
    assert path.name == "shayari_poem.json"
    assert st.load_poem(tmp_path / "run")["language"] == "Urdu"
    assert st.load_poem(tmp_path / "nothing") is None
