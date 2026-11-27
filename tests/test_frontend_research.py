import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_research_page_routed():
    page = (ROOT / "frontend" / "src" / "pages" / "Research.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/research/run" in page and "/thumbnail/check" in page and "no OCR" in page
    assert 'id: "research"' in app and "./pages/Research.jsx" in app


def test_main_registers_once_and_keeps_others():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_intel_routes(app, path") == 1
    assert "register_backup_routes" in src and "register_qa_routes" in src