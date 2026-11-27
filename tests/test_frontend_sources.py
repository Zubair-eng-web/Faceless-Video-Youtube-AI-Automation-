import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_sources_page_routed_and_safe():
    page = (ROOT / "frontend" / "src" / "pages" / "Sources.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/documentary" in page and "licensed=false" in page and "noopener" in page and "https?" in page
    assert 'id: "sources"' in app and "./pages/Sources.jsx" in app