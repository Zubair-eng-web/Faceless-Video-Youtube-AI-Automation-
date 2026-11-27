import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "frontend" / "src"


def _t(*p):
    return SRC.joinpath(*p).read_text(encoding="utf-8-sig")


def test_long_page_uses_existing_endpoints():
    s = _t("pages", "Long.jsx")
    for part in ('"/long"', '"/series"', '"/channels"', "/long/generate", "/long/resume", "/long/approve",
                 "/reject", "/publish", "/thumbnail", "/file"):
        assert part in s
    assert "export default function Long" in s


def test_long_page_stages_match_backend():
    import re
    s = _t("pages", "Long.jsx")
    m = re.search(r"export const STAGES = \[(.*?)\]", s, re.S)
    stages = re.findall(r'"(\w+)"', m.group(1))
    from app.services import long_pipeline as lp
    assert stages == [n for n, _ in lp.STAGES]


def test_publish_asks_confirmation():
    assert "window.confirm" in _t("pages", "Long.jsx")


def test_app_registers_long_and_keeps_others():
    s = _t("App.jsx")
    for name in ("Dashboard", "Videos", "Create", "Long", "Channels", "Analytics", "Settings"):
        assert 'from "./pages/%s.jsx"' % name in s
    soon = (s.split("const SOON") + [""])[1].split("]")[0]
    assert "Long-form" not in soon