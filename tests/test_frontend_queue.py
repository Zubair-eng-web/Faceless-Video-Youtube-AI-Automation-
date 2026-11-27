import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_queue_page_and_route():
    page = (ROOT / "frontend" / "src" / "pages" / "Queue.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/queue" in page and "export default function Queue" in page
    assert 'id: "queue"' in app and "./pages/Queue.jsx" in app


def test_main_registers_queue_once():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_queue_routes(app, path") == 1
    assert "register_long_routes" in src and "register_scene_routes" in src