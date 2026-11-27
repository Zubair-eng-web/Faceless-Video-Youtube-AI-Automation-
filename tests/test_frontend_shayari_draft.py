"""Step 115k: React Shayari page ka AI Draft tab."""
import inspect
from pathlib import Path

from app.api import shayari_routes

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "src" / "pages" / "Shayari.jsx").read_text(encoding="utf-8")


def test_draft_tab_and_routes():
    assert "AI Draft" in SRC
    for route in ("/shayari/draft", "/shayari/rhyme", "/shayari/drafts", "/shayari/pronounce",
                  "/shayari/pronounce/audio", "/shayari/pronounce/rule"):
        assert '"' + route in SRC, route


def test_legacy_note_removed_and_rights_reminder():
    assert "still on the legacy dashboard" not in SRC
    assert "not declared as your original work" in SRC
    assert "UNVERIFIED" in SRC


def test_backend_register_accepts_fakes():
    params = inspect.signature(shayari_routes.register_shayari_routes).parameters
    for name in ("draft_client", "synth", "preview_path"):
        assert name in params