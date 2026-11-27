import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_backups_page_routed():
    page = (ROOT / "frontend" / "src" / "pages" / "Backups.jsx").read_text(encoding="utf-8-sig")
    app = (ROOT / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8-sig")
    assert "/backups/restore" in page and "never included" in page
    assert 'id: "backups"' in app and "./pages/Backups.jsx" in app


def test_main_registers_once_and_keeps_others():
    src = (ROOT / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert src.count("register_backup_routes(app, path") == 1
    assert "register_audio_lab_routes" in src and "register_queue_routes" in src