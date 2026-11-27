from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_page_and_route_registered():
    page = (ROOT / "frontend/src/pages/Notifications.jsx").read_text(encoding="utf-8")
    assert "/notifications" in page and "read-all" in page
    app = (ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")
    assert 'id: "notifications"' in app and "Notifications.jsx" in app
    main = (ROOT / "app/api/main.py").read_text(encoding="utf-8")
    assert "register_notification_routes" in main