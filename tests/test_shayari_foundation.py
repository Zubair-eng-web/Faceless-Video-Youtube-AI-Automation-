import pytest

from app.services import shayari_core as core
from app.services import shayari_ledger as led


def test_flag_default_off(monkeypatch):
    monkeypatch.setattr(core.compliance, "env_value", lambda name, default="": default)
    assert core.enabled() is False


def test_flag_on(monkeypatch):
    monkeypatch.setattr(core.compliance, "env_value", lambda name, default="": "true")
    assert core.enabled() is True


def test_require_enabled_raises_when_off(monkeypatch):
    monkeypatch.setattr(core.compliance, "env_value", lambda name, default="": default)
    with pytest.raises(core.ShayariDisabledError):
        core.require_enabled()


def test_json_roundtrip_keeps_unicode(tmp_path):
    p = core.write_json(tmp_path / "a" / "x.json", {"t": "\u062f\u0644"})
    assert core.read_json(p) == {"t": "\u062f\u0644"}
    assert core.read_json(tmp_path / "missing.json") is None


def test_ledger_record_and_list(tmp_path):
    db = tmp_path / "t.db"
    rid = led.record_asset(db, "music", "track1.wav", "ACE-Step", "Apache-2.0", video_id=5,
                           run_dir=tmp_path, model="v1", prompt="sad piano", params={"bpm": 70}, seed=7,
                           cost_usd=0.0)
    assert rid >= 1
    items = led.list_assets(db, video_id=5)
    assert len(items) == 1
    assert items[0]["asset_type"] == "music"
    assert items[0]["params"] == {"bpm": 70}
    assert items[0]["seed"] == "7"
    assert led.list_assets(db, video_id=99) == []


def test_ledger_rejects_bad_type_and_empty_name(tmp_path):
    db = tmp_path / "t.db"
    with pytest.raises(ValueError):
        led.record_asset(db, "weird", "x", "s", "l")
    with pytest.raises(ValueError):
        led.record_asset(db, "image", "  ", "s", "l")


def test_ledger_sha256_of_file(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"hello")
    db = tmp_path / "t.db"
    led.record_asset(db, "clip", "a.bin", "Pixabay", "Pixabay License", path=f)
    assert len(led.list_assets(db)[0]["sha256"]) == 64
    assert led.sha256_of(tmp_path / "nope") == ""


def test_ledger_unlicensed_and_summary(tmp_path):
    db = tmp_path / "t.db"
    led.record_asset(db, "image", "ok.png", "Gemini", "Gemini API terms", video_id=1, cost_usd=0.04)
    led.record_asset(db, "clip", "bad.mp4", "someone", "unknown", video_id=1)
    led.record_asset(db, "font", "nosrc.ttf", "", "OFL", video_id=1)
    bad = led.unlicensed_assets(db, video_id=1)
    assert sorted(a["name"] for a in bad) == ["bad.mp4", "nosrc.ttf"]
    s = led.summary(db, video_id=1)
    assert s["total"] == 3 and s["by_type"]["image"] == 1 and s["cost_usd"] == 0.04


def test_ledger_export_json(tmp_path):
    db = tmp_path / "t.db"
    run = tmp_path / "run"
    led.record_asset(db, "voice", "v.mp3", "Edge TTS", "Microsoft terms", run_dir=run)
    path = led.export_json(db, run)
    data = core.read_json(path)
    assert path.name == "shayari_ledger.json"
    assert data["summary"]["total"] == 1 and data["assets"][0]["name"] == "v.mp3"
