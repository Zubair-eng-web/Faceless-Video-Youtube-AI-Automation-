import ast
import pathlib

from dashboard import skin

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_each_page_has_its_own_accent():
    assert "#7E22CE" in skin.css_for("Shayari Studio")
    assert "#0F766E" in skin.css_for("Videos")
    assert skin.DEFAULT_ACCENT in skin.css_for("Koi Naya Page")


def test_skin_is_light_only():
    css = skin.css_for("Dashboard")
    assert "color-scheme: light" in css and "prefers-color-scheme" not in css


def test_every_sidebar_page_has_an_accent():
    src = (ROOT / "dashboard" / "streamlit_app.py").read_text(encoding="utf-8-sig")
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PAGES" for t in node.targets):
            pages = ast.literal_eval(node.value)
            assert [p for p in pages if p not in skin.ACCENTS] == []
            return
    raise AssertionError("PAGES list nahi mili")