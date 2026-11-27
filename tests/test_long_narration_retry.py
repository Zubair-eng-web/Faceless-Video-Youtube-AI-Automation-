import inspect

from app.services import long_narration, tts


def test_long_narration_default_attempts_enable_fallback_voice():
    d = inspect.signature(long_narration.generate_long_voiceover).parameters["max_attempts"].default
    assert d >= 4  # doosri voice sirf max_attempts >= 4 par lagti hai


def test_long_and_short_use_same_retry():
    assert long_narration._synth_with_retry is tts._synth_with_retry