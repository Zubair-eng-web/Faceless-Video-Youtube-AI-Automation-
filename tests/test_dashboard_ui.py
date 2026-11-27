from dashboard.ui import badge_html, dashboard_numbers, nav_label


def test_numbers_and_labels():
    n = dashboard_numbers({"total": 9, "queued": 1, "generating": 2, "published": 3, "failed": 1, "publish_failed": 1}, [1, 2])
    assert n == {"total": 9, "in_production": 3, "published": 3, "failed": 2, "channels": 2}
    assert nav_label("Videos").endswith("Videos") and "ready" in badge_html("ready")
