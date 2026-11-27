from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_scene_page_wired():
    app = (ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")
    page = (ROOT / "frontend/src/pages/SceneEdit.jsx").read_text(encoding="utf-8")
    assert 'id: "scenes"' in app and "SceneEdit.jsx" in app
    assert '"/scenes/"' in page and "/scenes/replace-clip" in page
    for action in ('act("move"', 'act("duplicate"', 'act("delete"', 'act("swap"',
                   'act("settings"', 'act("render"'):
        assert action in page
    assert "owner_confirmed" in page


def test_scene_routes_registered_in_main():
    main = (ROOT / "app/api/main.py").read_text(encoding="utf-8")
    assert "register_scene_routes" in main
