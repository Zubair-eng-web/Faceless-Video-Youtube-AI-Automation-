import pytest

from app.services import app_settings as aps


def env(tmp_path, text):
    p = tmp_path / ".env"
    p.write_text(text, encoding="utf-8")
    return p


def test_public_blocked_when_auto_approve_on(tmp_path):
    p = env(tmp_path, "LONG_AUTO_APPROVE=true\n")
    with pytest.raises(aps.SettingsError):
        aps.update_app_settings({"DEFAULT_PRIVACY": "public"}, p)


def test_public_allowed_when_auto_approve_off(tmp_path):
    p = env(tmp_path, "LONG_AUTO_APPROVE=false\n")
    assert aps.update_app_settings({"DEFAULT_PRIVACY": "public"}, p)["DEFAULT_PRIVACY"] == "public"


def test_public_and_auto_approve_together_blocked(tmp_path):
    p = env(tmp_path, "")
    with pytest.raises(aps.SettingsError):
        aps.update_app_settings({"DEFAULT_PRIVACY": "public", "LONG_AUTO_APPROVE": "true"}, p)


def test_turning_auto_approve_on_blocked_if_public(tmp_path):
    p = env(tmp_path, "DEFAULT_PRIVACY=public\n")
    with pytest.raises(aps.SettingsError):
        aps.update_app_settings({"LONG_AUTO_APPROVE": "true"}, p)


def test_unrelated_update_not_blocked(tmp_path):
    p = env(tmp_path, "DEFAULT_PRIVACY=public\nLONG_AUTO_APPROVE=true\n")
    assert aps.update_app_settings({"DAILY_UPLOAD_LIMIT": 3}, p)["DAILY_UPLOAD_LIMIT"] == 3


def test_private_always_ok(tmp_path):
    p = env(tmp_path, "LONG_AUTO_APPROVE=true\n")
    assert aps.update_app_settings({"DEFAULT_PRIVACY": "private"}, p)["DEFAULT_PRIVACY"] == "private"
