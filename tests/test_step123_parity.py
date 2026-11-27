import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend" / "src"
PAGES = {"Chat": "chat", "Projects": "projects", "Variations": "variations",
         "Thumbnails": "thumbnails", "VoiceLibrary": "voices", "Usage": "usage"}


def _read(p):
    return p.read_text(encoding="utf-8-sig")


def test_new_pages_exist_and_export_default():
    for name in PAGES:
        src = _read(FRONT / "pages" / f"{name}.jsx")
        assert "export default function" in src


def test_generic_helpers_exist():
    src = _read(FRONT / "generic.jsx")
    for fn in ("Table", "Kv", "listOf"):
        assert fn in src


def test_app_routes_new_pages():
    app = _read(FRONT / "App.jsx")
    for name, pid in PAGES.items():
        assert f'id: "{pid}"' in app and f"./pages/{name}.jsx" in app


def test_old_pages_still_routed():
    app = _read(FRONT / "App.jsx")
    for pid in ("dashboard", "create", "videos", "production", "settings", "scenes", "health"):
        assert f'id: "{pid}"' in app


def test_pages_use_only_known_endpoints():
    used = {"Chat": "/chat", "Projects": "/projects", "Variations": "/variations",
            "Thumbnails": "/thumbnail", "VoiceLibrary": "/library/profiles", "Usage": "/usage"}
    for name, ep in used.items():
        assert ep in _read(FRONT / "pages" / f"{name}.jsx")


def test_light_theme_only_no_dark_toggle():
    for name in PAGES:
        assert "dark" not in _read(FRONT / "pages" / f"{name}.jsx").lower()