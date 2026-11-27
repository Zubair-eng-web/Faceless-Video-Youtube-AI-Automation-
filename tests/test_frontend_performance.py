import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_performance_page_routed():
    page = (ROOT / "frontend" / "src" / "pages" / "Performance.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/performance" in page and "/analytics/insights" in page and "no stats yet" in page
    assert 'id: "performance"' in app and "./pages/Performance.jsx" in app


def test_main_registers_once_and_keeps_others():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_perf_routes(app, path") == 1
    assert "register_intel_routes" in src and "register_backup_routes" in src