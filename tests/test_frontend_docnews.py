"""Step 115j: Documentary aur News React pages."""
from pathlib import Path

FE = Path(__file__).resolve().parent.parent / "frontend" / "src"


def read(rel):
    return (FE / rel).read_text(encoding="utf-8")


def test_documentary_page_uses_endpoints():
    src = read("pages/Documentary.jsx")
    for p in ["/documentary/templates", "/documentary/generate", "/documentary/resume", "/documentary\""]:
        assert p in src
    assert "channel_id" in src and "template: tpl" in src


def test_documentary_sources_only_http_links():
    src = read("pages/Documentary.jsx")
    assert "https?" in src and "noopener" in src


def test_news_page_uses_endpoints():
    src = read("pages/News.jsx")
    for p in ["/news/script", "/news/start", "/news/resume"]:
        assert p in src


def test_news_start_always_sends_approved_after_review():
    src = read("pages/News.jsx")
    assert "approved: true" in src
    assert "disabled={!approved" in src


def test_news_fictional_needs_ack_and_factual_needs_sources():
    src = read("pages/News.jsx")
    assert "fictional_ack: ack" in src
    assert "sources.length > 0" in src


def test_app_has_new_routes():
    app = read("App.jsx")
    assert 'import Documentary from "./pages/Documentary.jsx"' in app
    assert 'import News from "./pages/News.jsx"' in app
    assert 'id: "documentary"' in app and 'id: "news"' in app


def test_earlier_pages_still_registered():
    app = read("App.jsx")
    for pid in ["create", "long", "multi", "shayari", "channels", "settings"]:
        assert 'id: "%s"' % pid in app