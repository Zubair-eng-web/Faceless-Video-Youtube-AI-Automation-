import ast
import pathlib

from dashboard import theme
from dashboard import theme_light as tl

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _pages():
    src = (ROOT / "dashboard" / "streamlit_app.py").read_text(encoding="utf-8-sig")
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PAGES" for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("PAGES nahi mili")


def test_light_variables_and_merge_into_theme():
    assert "--bg:#f6f8fc" in tl.LIGHT_CSS
    assert tl.LIGHT_CSS in theme.CSS
    assert 'section[data-testid="stSidebar"]' in theme.CSS  # purane sidebar rules baqi


def test_every_page_has_accent():
    assert set(_pages()) <= set(tl.MODULE_COLORS)
    assert all(tl.is_hex(c) for c in tl.MODULE_COLORS.values())


def test_accent_css_and_default():
    assert "#0d9488" in tl.accent_css("My Projects")
    assert tl.accent_for("Unknown page") == tl.DEFAULT_ACCENT


def test_empty_state_escapes_html():
    out = tl.empty_state_html("<b>x</b>", "h")
    assert "&lt;b&gt;" in out and "<b>x" not in out