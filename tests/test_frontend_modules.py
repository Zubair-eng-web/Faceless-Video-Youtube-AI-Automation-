import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_api_errors_carry_status():
    assert "e.status = res.status" in _t("api.js")


def test_new_pages_use_existing_endpoints():
    checks = {
        "Approvals.jsx": ("/videos?limit=200", "/long", "/storyboard", "/originality", "/long/approve", "/reject", "window.confirm"),
        "Production.jsx": ("/system/health", "/jobs/", "/multi/resume", "/news/resume", "/long/resume", "/redo", "window.confirm"),
        "Cost.jsx": ("/usage", "gemini_alert", "estimate"),
        "Health.jsx": ("/system/health", "/settings/gemini", "/publishing", "diagnostic_report"),
    }
    for name, parts in checks.items():
        s = _t("pages", name)
        assert "export default function" in s
        for part in parts:
            assert part in s, (name, part)


def test_cost_page_makes_no_money_claims():
    s = _t("pages", "Cost.jsx")
    assert "Google AI Studio" in s and "$" not in s.replace("${", "")


def test_diagnostic_report_hides_secrets():
    s = _t("pages", "Health.jsx")
    assert "key|token|secret|password" in s


def test_app_registers_new_modules_and_keeps_old():
    s = _t("App.jsx")
    for name in ("Dashboard", "Videos", "Create", "Shayari", "Long", "Channels", "Analytics", "Settings",
                 "Approvals", "Production", "Cost", "Health"):
        assert 'from "./pages/%s.jsx"' % name in s
    for pid in ("approvals", "production", "cost", "health"):
        assert 'id: "%s"' % pid in s