import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGES = ROOT / "frontend" / "src" / "pages"


def test_extras_component_uses_existing_endpoints_and_degrades():
    src = (PAGES / "DashboardExtras.jsx").read_text(encoding="utf-8-sig")
    for ep in ('"/queue"', '"/qa"', '"/backups"'):
        assert ep in src
    assert "unavailable" in src


def test_dashboard_wired_and_original_content_kept():
    d = (PAGES / "Dashboard.jsx").read_text(encoding="utf-8-sig")
    assert d.count("<DashboardExtras />") == 1 and 'from "./DashboardExtras.jsx"' in d
    for keep in ("Upcoming publishing", "AI usage and quota", "Recent videos", "Pending approval", "In production"):
        assert keep in d