from pathlib import Path

import pytest

from app.core import db as core_db
from app.services import tts
from app.services import voice_library as lib


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "lib.db"
    lib.init_tables(path)
    return path


def add(db, tmp_path, data=b"abc", filename="logo.png", **kw):
    args = dict(kind="image", license_text="own work", owner_confirmed=True, library_dir=tmp_path / "lib")
    args.update(kw)
    return lib.add_asset_bytes(db, filename, data, **args)


def test_create_profile_defaults(db):
    p = lib.create_profile(db, "narrator", "Main  Narrator", "urdu")
    assert p["name"] == "Main Narrator"
    assert p["language"] == "Urdu"
    assert p["voice"] == tts.VOICES["Urdu"]
    assert p["rate"] == "+0%" and p["pitch"] == "+0Hz"
    assert lib.get_profile(db, p["id"])["kind"] == "narrator"


@pytest.mark.parametrize("kwargs", [
    {"kind": "robot", "name": "A"},
    {"kind": "host", "name": "  "},
    {"kind": "host", "name": "A", "language": "Klingon"},
    {"kind": "host", "name": "A", "language": "Urdu", "voice": "en-US-AndrewNeural"},
    {"kind": "host", "name": "A", "voice": "my_clone.wav"},
    {"kind": "host", "name": "A", "voice": "https://example.com/voice"},
    {"kind": "host", "name": "A", "rate_pct": 99},
    {"kind": "host", "name": "A", "pitch_hz": -50},
    {"kind": "host", "name": "A" * 61},
])
def test_create_profile_rejects_bad_input(db, kwargs):
    with pytest.raises(lib.LibraryError):
        lib.create_profile(db, **kwargs)


def test_duplicate_name_same_kind_only(db):
    lib.create_profile(db, "host", "Sara")
    with pytest.raises(lib.LibraryDuplicate):
        lib.create_profile(db, "host", "sara")
    assert lib.create_profile(db, "character", "Sara")["kind"] == "character"


def test_update_profile_and_language_switch(db):
    p = lib.create_profile(db, "character", "Hero", "English", rate_pct=5)
    q = lib.update_profile(db, p["id"], name="Hero Two", pitch_hz=3, description="brave")
    assert q["name"] == "Hero Two" and q["pitch"] == "+3Hz" and q["rate"] == "+5%"
    r = lib.update_profile(db, p["id"], language="Hindi")
    assert r["voice"] == tts.VOICES["Hindi"]
    with pytest.raises(lib.LibraryError):
        lib.update_profile(db, p["id"], kind="host")
    with pytest.raises(lib.LibraryNotFound):
        lib.update_profile(db, 999, name="x")


def test_list_profiles_filters(db):
    lib.create_profile(db, "host", "A", "English")
    lib.create_profile(db, "narrator", "B", "Urdu")
    assert [p["name"] for p in lib.list_profiles(db, kind="host")] == ["A"]
    assert [p["name"] for p in lib.list_profiles(db, language="Urdu")] == ["B"]
    assert len(lib.list_profiles(db)) == 2


def test_available_voices_has_default_and_matches_language():
    for lang in lib.LANG_PREFIX:
        voices = lib.available_voices(lang)
        assert tts.VOICES[lang] in voices
        assert all(v.startswith(lib.LANG_PREFIX[lang] + "-") for v in voices)
    with pytest.raises(lib.LibraryError):
        lib.available_voices("Klingon")


def test_apply_rules_single_pass_and_boundaries():
    rules = {"a": "b", "b": "c", "ai": "ay eye"}
    assert lib.apply_rules("a b AI maid", rules) == "b c ay eye maid"
    assert lib.apply_rules("hello", {}) == "hello"


def test_pronunciation_upsert_and_profile_override(db):
    p = lib.create_profile(db, "host", "Sara", "English")
    lib.add_pronunciation(db, "English", "AI", "ay eye")
    lib.add_pronunciation(db, "English", "ai", "ay aye")
    assert len(lib.list_pronunciations(db, "English", 0)) == 1
    assert lib.apply_pronunciation(db, "AI rocks", "English") == "ay aye rocks"
    lib.add_pronunciation(db, "English", "AI", "A I", p["id"])
    assert lib.apply_pronunciation(db, "AI rocks", "English") == "ay aye rocks"
    assert lib.apply_pronunciation(db, "AI rocks", "English", p["id"]) == "A I rocks"


def test_pronunciation_urdu_and_validation(db):
    jaan = "\u062c\u0627\u0646"
    lib.add_pronunciation(db, "Urdu", jaan, "jaan")
    assert lib.apply_pronunciation(db, "x " + jaan + " y", "Urdu") == "x jaan y"
    p = lib.create_profile(db, "host", "Sara", "English")
    with pytest.raises(lib.LibraryError):
        lib.add_pronunciation(db, "Urdu", "x", "y", p["id"])
    with pytest.raises(lib.LibraryError):
        lib.add_pronunciation(db, "English", " ", "y")
    with pytest.raises(lib.LibraryNotFound):
        lib.delete_pronunciation(db, 999)


def test_delete_profile_cleans_rules_and_unlinks_assets(db, tmp_path):
    p = lib.create_profile(db, "host", "Sara", "English")
    lib.add_pronunciation(db, "English", "AI", "A I", p["id"])
    asset = add(db, tmp_path, profile_id=p["id"])
    assert lib.delete_profile(db, p["id"]) is True
    assert lib.list_pronunciations(db, "English", p["id"]) == []
    assert lib.list_assets(db)[0]["id"] == asset["id"]
    assert lib.list_assets(db)[0]["profile_id"] == 0
    with pytest.raises(lib.LibraryNotFound):
        lib.get_profile(db, p["id"])


def test_resolve_profile(db):
    p = lib.create_profile(db, "narrator", "N", "English", voice="en-US-GuyNeural", rate_pct=-10, pitch_hz=2)
    lib.add_pronunciation(db, "English", "AI", "ay eye")
    r = lib.resolve_profile(db, p["id"], "AI rocks")
    assert r["voice"] == "en-US-GuyNeural" and r["rate"] == "-10%" and r["pitch"] == "+2Hz"
    assert r["text"] == "ay eye rocks"
    assert "text" not in lib.resolve_profile(db, p["id"])


def test_asset_requires_confirmation_license_and_format(db, tmp_path):
    with pytest.raises(lib.LibraryError):
        add(db, tmp_path, owner_confirmed=False)
    with pytest.raises(lib.LibraryError):
        add(db, tmp_path, license_text="  ")
    with pytest.raises(lib.LibraryError):
        add(db, tmp_path, filename="virus.exe")
    with pytest.raises(lib.LibraryError):
        add(db, tmp_path, filename="voice.mp3")  # kind image, ext audio
    with pytest.raises(lib.LibraryError):
        add(db, tmp_path, data=b"")
    assert lib.list_assets(db) == []


def test_asset_size_limit(db, tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "MAX_ASSET_BYTES", 10)
    with pytest.raises(lib.LibraryError):
        add(db, tmp_path, data=b"x" * 11)


def test_asset_stored_duplicate_and_delete(db, tmp_path):
    a = add(db, tmp_path, data=b"hello")
    f = Path(a["path"])
    assert f.is_file() and f.read_bytes() == b"hello"
    assert a["sha256"] and a["license"] == "own work"
    with pytest.raises(lib.LibraryDuplicate):
        add(db, tmp_path, data=b"hello", filename="other.png")
    assert [x["id"] for x in lib.list_assets(db, kind="image")] == [a["id"]]
    assert lib.list_assets(db, kind="audio") == []
    assert lib.delete_asset(db, a["id"], library_dir=tmp_path / "lib") is True
    assert not f.exists()
    with pytest.raises(lib.LibraryNotFound):
        lib.delete_asset(db, a["id"], library_dir=tmp_path / "lib")


def test_delete_asset_never_removes_file_outside_library(db, tmp_path):
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"x")
    with core_db.connect(db) as con:
        cur = con.execute(
            "INSERT INTO lib_assets (profile_id, kind, name, path, sha256, source, license, size_bytes, created_at) "
            "VALUES (0, 'image', 'o', ?, 'deadbeef', '', 'own', 1, 'now')", (str(outside),))
        aid = cur.lastrowid
    lib.delete_asset(db, aid, library_dir=tmp_path / "lib")
    assert outside.exists()
    assert lib.list_assets(db) == []


def test_add_asset_from_path(db, tmp_path):
    src = tmp_path / "pic.png"
    src.write_bytes(b"png-bytes")
    a = lib.add_asset(db, str(src), "image", "CC0", True, library_dir=tmp_path / "lib", name="Pic")
    assert a["name"] == "Pic"
    with pytest.raises(lib.LibraryError):
        lib.add_asset(db, str(tmp_path / "missing.png"), "image", "CC0", True)


def test_preview_profile_uses_profile_settings_and_rules(db, tmp_path):
    p = lib.create_profile(db, "narrator", "N", "English", voice="en-US-GuyNeural", rate_pct=-10, pitch_hz=2)
    lib.add_pronunciation(db, "English", "AI", "ay eye")
    calls = []

    def factory(pitch):
        async def synth(text, voice, rate, path):
            calls.append((text, voice, rate, pitch))
            Path(path).write_bytes(b"audio")
            return []
        return synth

    res = lib.preview_profile(db, p["id"], "AI rocks", tmp_path / "out", synth_factory=factory,
                              duration_fn=lambda _p: 1.5)
    assert calls == [("ay eye rocks", "en-US-GuyNeural", "-10%", "+2Hz")]
    assert res["duration"] == 1.5 and Path(res["path"]).exists()
    assert res["text"] == "ay eye rocks"