from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_page_and_route_registered():
    page = (ROOT / "frontend/src/pages/Repurpose.jsx").read_text(encoding="utf-8")
    assert "/repurpose" in page and "Cut Short" in page
    app = (ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")
    assert 'id: "repurpose"' in app and "Repurpose.jsx" in app
    main = (ROOT / "app/api/main.py").read_text(encoding="utf-8")
    assert "register_repurpose_routes" in main