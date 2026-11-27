import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend" / "src"


def _r(p):
    return p.read_text(encoding="utf-8-sig")


def test_delete_button_uses_existing_route_with_confirm():
    src = _r(FRONT / "DeleteButton.jsx")
    assert '"DELETE"' in src and "/videos/" in src and "window.confirm" in src


def test_thumbnails_have_delete():
    assert "DeleteButton" in _r(FRONT / "pages" / "Thumbnails.jsx")


def test_content_hub_routed():
    app = _r(FRONT / "App.jsx")
    assert 'id: "hub"' in app and "./pages/ContentHub.jsx" in app
    hub = _r(FRONT / "pages" / "ContentHub.jsx")
    for href in ("#/create", "#/long", "#/documentary", "#/news", "#/shayari"):
        assert href in hub


def test_aqua_border_css():
    assert "aqua-border" in _r(FRONT / "styles.css")


def test_utf8_console_fix():
    assert "UTF8_CONSOLE_FIX" in _r(ROOT / "app" / "api" / "main.py")