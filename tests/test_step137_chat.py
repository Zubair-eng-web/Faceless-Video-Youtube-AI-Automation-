import pathlib
SRC = (pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src" / "pages" / "Chat.jsx").read_text(encoding="utf-8-sig")


def test_chat_uses_existing_endpoints():
    for ep in ('"/chat"', '"/create/content"', '"/create/image"'):
        assert ep in SRC


def test_chat_features_present():
    for word in ("New chat", "Regenerate", "Copy", "localStorage", "Shift"):
        assert word in SRC or word.lower() in SRC.lower()
    assert "export default function Chat" in SRC


def test_light_theme_only():
    assert "dark" not in SRC.lower()