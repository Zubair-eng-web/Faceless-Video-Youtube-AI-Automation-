from app.services import shayari_pronounce as p


def test_rule_applies_only_to_whole_word_and_only_urdu(tmp_path):
    rules = {"ab": "XX"}
    assert p.apply("ab abc ab", "Urdu", rules) == "XX abc XX"
    assert p.apply("ab", "English", rules) == "ab"


def test_tatweel_removed_and_add_rule(tmp_path):
    assert p.apply("ک\u0640ا", "Urdu", {}) == "کا"
    f = tmp_path / "d.json"
    p.add_rule("a", "b", f)
    assert p.load_rules(f) == {"a": "b"}