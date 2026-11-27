import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_assets_page_endpoints_and_safety():
    s = _t("pages", "Assets.jsx")
    for part in ("/assets?", "/assets/duplicates", "/assets/file", "/jobs/cleanup", "/library/assets/",
                 "window.confirm", "dry_run=true"):
        assert part in s
    assert "export default function Assets" in s
    assert '"DELETE", "/assets' not in s


def test_file_url_handles_existing_query():
    assert 'path.includes("?")' in _t("api.js")


def test_app_registers_assets_and_keeps_others():
    s = _t("App.jsx")
    assert 'from "./pages/Assets.jsx"' in s and 'id: "assets"' in s
    for name in ("Dashboard", "Videos", "Calendar", "Approvals", "Production", "Cost", "Health"):
        assert 'from "./pages/%s.jsx"' % name in s