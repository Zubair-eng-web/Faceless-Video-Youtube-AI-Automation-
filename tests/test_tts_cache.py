import pytest

from app.services.tts import TTSError, WordTiming, _synth_with_retry


async def _bad(text, voice, rate, p):
    raise RuntimeError("network call nahi honi chahiye")


def test_cache_reuses_successful_scene(tmp_path):
    path = tmp_path / "scene_01.mp3"
    calls = []

    async def good(text, voice, rate, p):
        calls.append(voice)
        p.write_bytes(b"audio")
        return [WordTiming(text="hello", start=0.0, end=0.5)]

    _synth_with_retry(good, "Hello world", "en-US-AndrewNeural", "+0%", path, 3, lambda s: None)
    path.unlink()
    words = _synth_with_retry(_bad, "Hello world", "en-US-AndrewNeural", "+0%", path, 3, lambda s: None)
    assert [w.text for w in words] == ["hello"]
    assert path.exists()
    assert len(calls) == 1


def test_cache_miss_on_different_text(tmp_path):
    path = tmp_path / "scene_02.mp3"

    async def good(text, voice, rate, p):
        p.write_bytes(b"audio")
        return [WordTiming(text="a", start=0.0, end=0.1)]

    _synth_with_retry(good, "First text", "en-US-AndrewNeural", "+0%", path, 3, lambda s: None)
    with pytest.raises(TTSError):
        _synth_with_retry(_bad, "Other text", "en-US-AndrewNeural", "+0%", path, 2, lambda s: None)
