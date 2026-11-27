import pytest


@pytest.fixture(autouse=True)
def _no_auth_from_env(monkeypatch):
    """Tests .env ke AUTH_REQUIRED / GOOGLE_LOGIN se mutasir na hon."""
    monkeypatch.setenv("AUTH_REQUIRED", "false")
    monkeypatch.setenv("GOOGLE_LOGIN", "false")
    yield

import os as _os
_os.environ.setdefault("COMPLIANCE_GUARD", "false")
_os.environ.setdefault("PUBLISH_MIN_GAP_MINUTES", "0")
_os.environ.setdefault("SYNTHETIC_DISCLOSURE", "false")
