import base64
import json
import math
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core import db
from app.services import audio_lab as al
from app.api.audio_lab_routes import register_audio_lab_routes

OK_LOG = "[Parsed_volumedetect_1] mean_volume: -20.0 dB\n[Parsed_volumedetect_1] max_volume: -3.0 dB\n"
INFO = {"duration": 10.0, "has_audio": True}


def codes(info, log):
    return [i["code"] for i in al.evaluate(info, log)[0]]


def test_clean_audio():
    issues, stats = al.evaluate(INFO, OK_LOG)
    assert issues == [] and stats["mean_db"] == -20.0


def test_corrupted_when_no_stream():
    assert codes({"duration": 0, "has_audio": False}, "") == ["corrupted"]


def test_quiet_loud_clipping():
    assert "too_quiet" in codes(INFO, "mean_volume: -40.0 dB\nmax_volume: -10.0 dB")
    assert "too_loud" in codes(INFO, "mean_volume: -5.0 dB\nmax_volume: -2.0 dB")
    assert "clipping" in codes(INFO, "mean_volume: -15.0 dB\nmax_volume: 0.0 dB")


def test_silent_and_json_safe():
    issues, stats = al.evaluate(INFO, "mean_volume: -inf dB\nmax_volume: -inf dB")
    assert [i["code"] for i in issues] == ["silent"]
    json.dumps(stats)  # -inf JSON ko nahi todta


def test_silences():
    log = "silence_start: 0\nsilence_end: 2.0 | silence_duration: 2.0\nsilence_start: 5.0\nsilence_end: 7.0 | silence_duration: 2.0\n" + OK_LOG
    c = codes(INFO, log)
    assert "leading_silence" in c and "long_silence" in c


def test_analyze_handles_probe_failure():
    def bad(p):
        raise ValueError("boom")
    r = al.analyze_audio("x.mp3", probe=bad)
    assert r["issues"][0]["code"] == "corrupted" and r["score"] == 85


def test_balance():
    assert al.balance(-20, -35)["status"] == "ok"
    assert al.balance(-20, -24)["status"] == "music_too_loud"
    assert al.balance(-20, -60)["status"] == "music_too_quiet"
    assert al.balance(None, -30)["available"] is False


def test_consistency():
    assert al.consistency({"a": -20, "b": -22})["ok"] is True
    assert al.consistency({"a": -20, "b": -35})["ok"] is False
    assert al.consistency({"a": -20})["available"] is False


ASS = ("Dialogue: 0,0:00:00.50,0:00:02.00,Default,,0,0,0,,a\n"
       "Dialogue: 0,0:00:06.00,0:00:08.00,Default,,0,0,0,,b\n")


def test_sync():
    c = [i["code"] for i in al.sync_check(ASS, 7.0)]
    assert "caption_gap" in c and "caption_overrun" in c
    assert al.sync_check("", 5)[0]["code"] == "no_captions"


def test_run_lab_with_fake_analyzer(tmp_path):
    (tmp_path / "audio").mkdir()
    for n, m in (("scene_01.mp3", -20.0), ("scene_02.mp3", -30.0)):
        (tmp_path / "audio" / n).write_bytes(b"x")
    (tmp_path / "video.mp4").write_bytes(b"x")
    (tmp_path / "captions.ass").write_text(ASS, encoding="utf-8")
    means = {"video.mp4": -20.0, "scene_01.mp3": -20.0, "scene_02.mp3": -30.0}

    def fake(p):
        return {"issues": [], "stats": {"duration": 9.0, "mean_db": means[p.name]}, "score": 100, "grade": "A"}
    out = al.run_lab(tmp_path, analyze=fake)
    assert out["available"] and (tmp_path / "audio_lab.json").exists()
    assert any(i["code"] == "inconsistent_loudness" for i in out["issues"])
    assert al.load_saved(tmp_path)["score"] == 100


def test_run_lab_empty_folder(tmp_path):
    assert al.run_lab(tmp_path)["available"] is False


def test_routes(tmp_path, monkeypatch):
    p = tmp_path / "a.db"
    db.init_db(p)
    run = tmp_path / "run"
    run.mkdir()
    vid = db.create_job(p, None, "Moon", "English")
    db.set_run_dir(p, vid, str(run))
    app = FastAPI()
    register_audio_lab_routes(app, p)
    c = TestClient(app)
    assert c.get(f"/videos/{vid}/audio-lab").json()["available"] is False
    assert c.post(f"/videos/{vid}/audio-lab/run").json()["available"] is False
    assert c.get("/videos/999/audio-lab").status_code == 404
    monkeypatch.setattr(al, "analyze_audio", lambda f: {"issues": [], "stats": {}, "score": 100, "grade": "A"})
    good = base64.b64encode(b"abcd").decode()
    assert c.post("/audio-lab/validate-upload", json={"filename": "r.mp3", "data_base64": good}).json()["score"] == 100
    assert c.post("/audio-lab/validate-upload", json={"filename": "r.exe", "data_base64": good}).status_code == 422
    assert c.post("/audio-lab/validate-upload", json={"filename": "r.mp3", "data_base64": "!!!!"}).status_code == 422