import json

import pytest

from app.services import captions_source as cso
from app.services.captions_srt import CaptionError


def _scene(n, words, dur):
    return {"audio": {"number": n, "path": f"missing_{n}.mp3", "start_offset": 0.0, "duration": dur,
                      "words": [{"text": t, "start": s, "end": e} for t, s, e in words]}}


def test_long_scene_files_offsets_from_probe(tmp_path):
    nd = tmp_path / "narration"
    nd.mkdir()
    mp3 = tmp_path / "s1.mp3"
    mp3.write_bytes(b"x")                      # probe sirf asli file par chalta hai
    s1 = _scene(1, [("Hi", 0.1, 0.4), ("there.", 0.4, 0.9)], 2.0)
    s1["audio"]["path"] = str(mp3)
    (nd / "scene_001.json").write_text(json.dumps(s1), encoding="utf-8")
    (nd / "scene_002.json").write_text(json.dumps(_scene(2, [("Next", 0.1, 0.5)], 1.5)), encoding="utf-8")
    words = cso.words_from_run(tmp_path, probe=lambda p: 2.5)
    assert words[2][0] == "Next" and words[2][1] == pytest.approx(2.6)


def test_fallback_to_json_duration(tmp_path):
    nd = tmp_path / "narration"
    nd.mkdir()
    for i, d in ((1, 2.0), (2, 1.5)):
        (nd / f"scene_00{i}.json").write_text(json.dumps(_scene(i, [("w", 0.0, 0.2)], d)), encoding="utf-8")
    words = cso.words_from_run(tmp_path)
    assert words[1][1] == pytest.approx(2.0)


def test_short_voiceover_json(tmp_path):
    vo = {"path": "a.mp3", "voice": "v", "duration": 5.0, "scenes": [
        {"number": 1, "path": "a", "start_offset": 0.0, "duration": 2.0, "words": [{"text": "A.", "start": 0.1, "end": 0.5}]},
        {"number": 2, "path": "b", "start_offset": 2.0, "duration": 3.0, "words": [{"text": "B", "start": 0.2, "end": 0.6}]}]}
    (tmp_path / "voiceover.json").write_text(json.dumps(vo), encoding="utf-8")
    out = cso.build_run_srt(tmp_path)
    text = out.read_text(encoding="utf-8")
    assert "00:00:02,200 --> 00:00:02,600" in text and text.count("-->") == 2


def test_urdu_utf8_roundtrip(tmp_path):
    nd = tmp_path / "narration"
    nd.mkdir()
    (nd / "scene_001.json").write_text(json.dumps(_scene(1, [("\u06a9\u06cc\u0627", 0.1, 0.3)], 1.0), ensure_ascii=False), encoding="utf-8")
    out = cso.build_run_srt(tmp_path, probe=lambda p: None)
    assert "\u06a9\u06cc\u0627" in out.read_text(encoding="utf-8")


def test_nothing_found(tmp_path):
    with pytest.raises(CaptionError):
        cso.words_from_run(tmp_path)
