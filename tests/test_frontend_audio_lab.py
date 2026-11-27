import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_audio_lab_page_routed():
    page = (ROOT / "frontend" / "src" / "pages" / "AudioLab.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/audio-lab/run" in page and "/library/profiles" in page
    assert 'id: "audiolab"' in app and "./pages/AudioLab.jsx" in app


def test_main_registers_once_and_keeps_others():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_audio_lab_routes(app, path") == 1
    assert "register_story_intel_routes" in src and "register_qa_routes" in src