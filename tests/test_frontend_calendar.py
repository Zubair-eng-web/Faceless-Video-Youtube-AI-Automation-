import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_calendar_uses_existing_endpoints_and_rules():
    s = _t("pages", "Calendar.jsx")
    for part in ("/videos?limit=200", "/channels", "/publishing", "/schedule", "/unschedule", "/retry-publish",
                 "publish_failed", "status === \"approved\"", "window.confirm", "draggable"):
        assert part in s
    assert "export default function Calendar" in s


def test_calendar_blocks_past_and_explains_auto_publish():
    s = _t("pages", "Calendar.jsx")
    assert "cannot schedule a video in the past" in s
    assert "Auto publish is OFF" in s


def test_app_registers_calendar():
    s = _t("App.jsx")
    assert 'from "./pages/Calendar.jsx"' in s and 'id: "calendar"' in s
    for name in ("Dashboard", "Videos", "Create", "Approvals", "Production", "Cost", "Health"):
        assert 'from "./pages/%s.jsx"' % name in s


def test_backend_schedule_rule_matches_calendar():
    root = pathlib.Path(__file__).resolve().parents[1]
    src = (root / "app" / "core" / "db_publish.py").read_text(encoding="utf-8-sig")
    assert 'row["status"] != "approved"' in src