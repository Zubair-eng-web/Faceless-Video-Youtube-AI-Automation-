import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_shayari_page_uses_existing_endpoints():
    s = _t("pages", "Shayari.jsx")
    for part in ("/shayari/videos", "/shayari/analyze", "/shayari/generate", "/checklist", "/approve",
                 "confirmed_original", "death_year", "license_note"):
        assert part in s
    assert "export default function Shayari" in s


def test_app_registers_shayari_and_all_pages():
    s = _t("App.jsx")
    for name in ("Dashboard", "Videos", "Create", "Shayari", "Long", "Channels", "Analytics", "Settings"):
        assert 'from "./pages/%s.jsx"' % name in s
    assert "SOON" not in s


def test_shayari_routes_patched():
    root = pathlib.Path(__file__).resolve().parents[1]
    assert '"/shayari/videos"' in (root / "app" / "api" / "shayari_routes.py").read_text(encoding="utf-8-sig")