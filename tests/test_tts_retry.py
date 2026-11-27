from pathlib import Path

from app.services import tts


def test_fallback_voice_on_last_attempt(tmp_path):
    used = []

    async def synth(text, voice, rate, path):
        used.append(voice)
        if len(used) < 4:
            raise RuntimeError("No audio was received")
        return []

    tts._synth_with_retry(synth, "x", "ur-PK-AsadNeural", "+0%", Path(tmp_path / "a.mp3"), 4, lambda s: None)
    assert used[:3] == ["ur-PK-AsadNeural"] * 3
    assert used[3] == "ur-PK-UzmaNeural"


def test_gives_up_after_max(tmp_path):
    async def synth(text, voice, rate, path):
        raise RuntimeError("No audio was received")

    try:
        tts._synth_with_retry(synth, "x", "en-US-AndrewNeural", "+0%", Path(tmp_path / "a.mp3"), 3, lambda s: None)
    except tts.TTSError as exc:
        assert "3 koshish" in str(exc)
    else:
        raise AssertionError("TTSError nahi uthi")