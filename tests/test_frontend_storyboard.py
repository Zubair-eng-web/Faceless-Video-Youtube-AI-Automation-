import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_storyboard_page_routed():
    page = (ROOT / "frontend" / "src" / "pages" / "Storyboard.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/storyboard/analysis" in page and "/redo" in page
    assert 'id: "storyboard"' in app and "./pages/Storyboard.jsx" in app


def test_main_registers_once_and_keeps_others():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_story_intel_routes(app, path") == 1
    assert "register_qa_routes" in src and "register_queue_routes" in src