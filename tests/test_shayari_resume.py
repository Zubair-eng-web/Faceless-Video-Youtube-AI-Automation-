import pytest

from app.services import shayari_core as core
from app.services import shayari_pipeline as sp


def test_missing_resume_folder_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("SHAYARI_ENABLED", "true")
    with pytest.raises(core.ShayariError):
        sp.run_shayari_pipeline("a b c", resume_dir=tmp_path / "nahi_hai", progress=lambda m: None)