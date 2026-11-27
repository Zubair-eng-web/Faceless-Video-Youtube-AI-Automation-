import ast
import pathlib
import re

from dashboard import create_page as cp

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPECTED_PAGES = ["Dashboard", "Create Video", "Chat Assistant", "Videos", "My Projects", "Generate", "Channels", "Production",
                  "Analytics", "Variations", "Long-form", "Shorts", "Shayari Studio", "Content Library", "Thumbnail Studio",
                  "AI Voiceover", "Settings", "Profile"]


def test_sidebar_pages_unchanged():
    src = (ROOT / "dashboard" / "streamlit_app.py").read_text(encoding="utf-8-sig")
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PAGES" for t in node.targets):
            assert ast.literal_eval(node.value) == EXPECTED_PAGES
            return
    raise AssertionError("PAGES list nahi mili")


def test_no_multi_page_in_sidebar():
    src = (ROOT / "dashboard" / "streamlit_app.py").read_text(encoding="utf-8-sig")
    assert "multi_panel" not in src and "Multi-Topic" not in src


def test_main_registers_old_and_new_routes():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert "register_long_routes" in src and "register_multi_routes" in src


class Rec:
    def __init__(self):
        self.calls = []

    def generate(self, **kw):
        self.calls.append(("generate", kw))
        return {"id": 1}

    def _request(self, method, path, **kw):
        self.calls.append((method, path, kw))

        class R:
            def json(self_inner):
                return {"id": 2}
        return R()


def test_short_submit_uses_old_generate():
    c = Rec()
    cp.submit(c, "short", "Moon", None, "English", 60, 10.0)
    assert c.calls[0][0] == "generate" and c.calls[0][1]["seconds"] == 60


def test_single_long_submit_uses_old_endpoint():
    c = Rec()
    cp.submit(c, "long", "Moon", None, "English", 40, 12.0)
    method, path, kw = c.calls[0]
    assert (method, path) == ("POST", "/long/generate") and kw["json"]["minutes"] == 12.0


def test_validation_rules_unchanged():
    assert cp.validate("long", "ab", "") is not None
    assert cp.validate("short", "", "") is not None
    assert cp.validate("short", "Moon", "") is None
def test_shayari_page_in_sidebar_and_routed():
    src = (ROOT / "dashboard" / "streamlit_app.py").read_text(encoding="utf-8-sig")
    assert 'page == "Shayari Studio"' in src and "shayari_page" in src


def test_create_page_has_no_studio_radio():
    src = (ROOT / "dashboard" / "create_page.py").read_text(encoding="utf-8-sig")
    assert "shayari_panel" not in src
