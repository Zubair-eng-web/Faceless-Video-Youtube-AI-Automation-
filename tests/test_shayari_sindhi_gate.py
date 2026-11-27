import pytest

from app.services import shayari_core as core
from app.services import shayari_pipeline as sp

SINDHI = "\u06aa\u064a\u0626\u0646 \u0622\u0647\u064a\u0648\n\u0627\u0684 \u0645\u0648\u0633\u0645 \u068f\u0627\u068d\u0648"


def test_sindhi_gemini_off_by_default_stops_before_any_request(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "true")
    monkeypatch.setenv("SINDHI_GEMINI_TTS", "false")
    with pytest.raises(Exception) as e:
        sp.run_shayari_pipeline(SINDHI, language="Sindhi", rights={"type": "original", "confirmed_original": True},
                                out_root=tmp_path / "runs", progress=lambda m: None,
                                analyze_fn=lambda poem, client=None, **kw: {"overall_emotion": "neutral", "units": []})
    assert "SINDHI_GEMINI_TTS" in str(e.value)