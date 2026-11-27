import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1] / "frontend"


def _t(*p):
    return ROOT.joinpath(*p).read_text(encoding="utf-8-sig")


def test_palette_tokens_and_light_only():
    css = _t("src", "styles.css")
    for token in ("#F7F8FC", "#7655E9", "#16A6C5", "#172033", "#718096", "#E7E9F0", "#16A36A", "#E9A23B", "#E45467"):
        assert token in css
    assert "prefers-color-scheme: dark" not in css
    assert "data-theme" not in _t("src", "App.jsx")


def test_reduced_motion_and_animations_present():
    css = _t("src", "styles.css")
    assert "prefers-reduced-motion: reduce" in css
    for part in ("@keyframes viewIn", "@keyframes sh", ".card:hover .thumb img", ".collapsed", ".btn:active"):
        assert part in css
    assert "matchMedia" in _t("src", "ui.jsx") and "CountUp" in _t("src", "ui.jsx")


def test_lucide_installed_and_sidebar_collapses():
    pkg = json.loads(_t("package.json"))
    assert "lucide-react" in pkg.get("dependencies", {})
    app = _t("src", "App.jsx")
    assert "lucide-react" in app and "collapsed" in app