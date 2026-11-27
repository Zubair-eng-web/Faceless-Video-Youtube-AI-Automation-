import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPECTED_PAGES = ["Dashboard", "Create Video", "Chat Assistant", "Videos", "My Projects", "Generate", "Channels",
                  "Production", "Analytics", "Variations", "Long-form", "Shorts", "Shayari Studio", "Content Library",
                  "Thumbnail Studio", "AI Voiceover", "Settings", "Profile"]


def _read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8-sig")


def test_sidebar_pages_unchanged():
    for node in ast.parse(_read("dashboard", "streamlit_app.py")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PAGES" for t in node.targets):
            assert ast.literal_eval(node.value) == EXPECTED_PAGES
            return
    raise AssertionError("PAGES list nahi mili")


def test_news_not_in_sidebar_but_in_create_page():
    assert "news_panel" not in _read("dashboard", "streamlit_app.py")
    cp = _read("dashboard", "create_page.py")
    assert "News / Talk Show" in cp and "render_news" in cp


def test_old_long_modes_still_present():
    cp = _read("dashboard", "create_page.py")
    for name in ("Single topic", "Multi-Topic Builder", "Documentary Studio"):
        assert name in cp


def test_main_registers_news_and_old_routes():
    src = _read("app", "api", "main.py")
    for name in ("register_multi_routes", "register_long_routes", "register_news_routes"):
        assert name in src


def test_news_panel_importable():
    from dashboard import news_panel
    assert callable(news_panel.render_news)