import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_api_has_apisend_and_old_helpers():
    s = _t("api.js")
    for name in ("apiGet", "apiPost", "apiSend", "fileUrl", "useApi"):
        assert name in s


def test_channels_page_uses_existing_endpoints():
    s = _t("pages", "Channels.jsx")
    for part in ('"/channels"', '"/production"', "/schedule", "/branding", "/youtube/status", "/youtube/connect"):
        assert part in s
    assert "export default function Channels" in s


def test_app_registers_channels_and_keeps_old_pages():
    s = _t("App.jsx")
    for name in ("Dashboard", "Videos", "Create", "Channels"):
        assert 'from "./pages/%s.jsx"' % name in s
    soon = (s.split("const SOON") + [""])[1].split("]")[0]
    assert "Channels" not in soon and "Create Video" not in soon