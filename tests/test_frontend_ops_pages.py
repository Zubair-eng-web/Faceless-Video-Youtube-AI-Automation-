import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_analytics_uses_existing_endpoints():
    s = _t("pages", "Analytics.jsx")
    for part in ('"/analytics"', "/analytics/refresh", "/analytics/insights"):
        assert part in s
    assert "export default function Analytics" in s


def test_settings_uses_existing_endpoint_and_keys():
    s = _t("pages", "Settings.jsx")
    assert "/settings/app" in s
    for key in ("AUTO_PUBLISH", "AUTO_PRODUCE", "LONG_AUTO_APPROVE", "DEFAULT_PRIVACY", "DAILY_UPLOAD_LIMIT"):
        assert key in s
    assert "window.confirm" in s


def test_app_registers_all_pages():
    s = _t("App.jsx")
    for name in ("Dashboard", "Videos", "Create", "Channels", "Analytics", "Settings"):
        assert 'from "./pages/%s.jsx"' % name in s
    soon = (s.split("const SOON") + [""])[1].split("]")[0]
    assert "Analytics" not in soon and "Settings" not in soon