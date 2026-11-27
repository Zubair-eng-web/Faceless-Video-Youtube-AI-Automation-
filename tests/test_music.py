import json
import random

from app.services.music import (
    library_tracks,
    list_tracks,
    mood_from_text,
    path_for_track,
    pick_track,
    plan_music_segments,
    recommend_track,
)


def _make(tmp_path, names):
    for n in names:
        p = tmp_path / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")


def test_list_tracks_folder_prefix_and_other(tmp_path):
    _make(tmp_path, ["calm/a.mp3", "dramatic_b.mp3", "random.mp3", "notes.txt"])
    t = list_tracks(tmp_path)
    assert [p.name for p in t["calm"]] == ["a.mp3"]
    assert [p.name for p in t["dramatic"]] == ["dramatic_b.mp3"]
    assert [p.name for p in t["any"]] == ["random.mp3"]


def test_pick_prefers_mood(tmp_path):
    _make(tmp_path, ["calm/a.mp3", "upbeat/b.mp3"])
    for seed in range(5):
        assert pick_track(tmp_path, "upbeat", random.Random(seed)).name == "b.mp3"


def test_pick_falls_back_to_any_track(tmp_path):
    _make(tmp_path, ["calm/a.mp3"])
    assert pick_track(tmp_path, "dramatic").name == "a.mp3"


def test_pick_none_when_empty_or_missing(tmp_path):
    assert pick_track(tmp_path) is None
    assert pick_track(tmp_path / "nahi") is None


def test_mood_from_text():
    assert mood_from_text("shocking war danger") == "dramatic"
    assert mood_from_text("hidden mystery unknown") == "mysterious"
    assert mood_from_text("") == "calm"


def test_catalog_tracks_are_license_gated_and_recommendable(tmp_path):
    _make(tmp_path, ["calm/peace.mp3", "dramatic/unknown.mp3"])
    catalog = {
        "tracks": [
            {"id": "calm/peace.mp3", "title": "Peace", "moods": ["calm"],
             "categories": ["spiritual-peaceful"], "license_status": "verified"},
            {"id": "dramatic/unknown.mp3", "title": "Mystery", "moods": ["mysterious"],
             "categories": ["mystery-dark-ambient"], "license_status": "unverified"},
        ]
    }
    (tmp_path / "library.json").write_text(json.dumps(catalog), encoding="utf-8")
    assert [row["title"] for row in library_tracks(tmp_path, include_unverified=False)] == ["Peace", "Mystery"]
    assert recommend_track(tmp_path, "peaceful prayer")["title"] == "Peace"
    assert path_for_track(tmp_path, "calm/peace.mp3", require_license=True).name == "peace.mp3"
    try:
        path_for_track(tmp_path, "dramatic/unknown.mp3", require_license=True)
    except ValueError as exc:
        assert "verified license" in str(exc)
    else:
        raise AssertionError("unverified audio must not be selectable")


def test_auto_music_changes_tracks_at_script_mood_boundaries(tmp_path):
    _make(tmp_path, ["calm/peace.mp3", "dramatic/tension.mp3"])
    (tmp_path / "library.json").write_text(json.dumps({
        "tracks": [
            {"id": "calm/peace.mp3", "title": "Peace", "moods": ["calm"], "license_status": "verified"},
            {"id": "dramatic/tension.mp3", "title": "Tension", "moods": ["dramatic"], "license_status": "verified"},
        ]
    }), encoding="utf-8")
    segments = plan_music_segments(
        ["A peaceful forest", "A war erupts"], [2.0, 3.0], tmp_path, rng=random.Random(1),
    )
    assert [segment["mood"] for segment in segments] == ["calm", "dramatic"]
    assert [(segment["start"], segment["end"]) for segment in segments] == [(0.0, 2.0), (2.0, 5.0)]
