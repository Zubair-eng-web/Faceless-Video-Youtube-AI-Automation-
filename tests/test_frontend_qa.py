import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_qa_page_routed():
    page = (ROOT / "frontend" / "src" / "pages" / "QA.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/qa" in page and "export default function QA" in page
    assert 'id: "qa"' in app and "./pages/QA.jsx" in app


def test_main_registers_qa_once_and_keeps_queue():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_qa_routes(app, path") == 1
    assert "register_queue_routes" in src