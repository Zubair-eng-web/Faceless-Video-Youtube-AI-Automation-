import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_api_has_get_and_post():
    s = _t("api.js")
    assert "export async function apiGet" in s and "export async function apiPost" in s
    assert "X-API-Key" in s


def test_create_page_uses_existing_endpoints():
    s = _t("pages", "Create.jsx")
    assert '"/long/generate"' in s and '"/generate"' in s and '"/channels"' in s
    assert "export default function Create" in s


def test_app_registers_pages_and_keeps_old():
    s = _t("App.jsx")
    for name in ("Dashboard", "Videos", "Create"):
        assert 'from "./pages/%s.jsx"' % name in s
    assert 'id: "create"' in s and "\"Create Video\"" not in (s.split("const SOON") + [""])[1].split("]")[0]