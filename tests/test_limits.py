import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import auth
from app.api.limits import install_limits
from app.core import db, db_limits, db_production
from app.core.context import CURRENT_USER

U1 = {"id": "u1", "email": "a@x.com", "role": "user"}
U2 = {"id": "u2", "email": "b@x.com", "role": "user"}


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    return p


def as_user(user, fn, *a, **k):
    tok = CURRENT_USER.set(user)
    try:
        return fn(*a, **k)
    finally:
        CURRENT_USER.reset(tok)


def test_same_name_for_different_users_ok(path):
    as_user(U1, db.create_channel, path, "Space")
    as_user(U2, db.create_channel, path, "Space")
    assert len(as_user(U1, db.list_channels, path)) == 1


def test_same_name_same_user_blocked_case_insensitive(path):
    as_user(U1, db.create_channel, path, "Space")
    with pytest.raises(db.DuplicateChannelError):
        as_user(U1, db.create_channel, path, "space")


def test_job_inherits_channel_owner_without_context(path):
    ch = as_user(U1, db.create_channel, path, "Space")
    vid = db.create_job(path, ch["id"], "t", "English")
    with db.connect(path) as con:
        assert con.execute("SELECT user_id FROM videos WHERE id = ?", (vid,)).fetchone()[0] == "u1"


def test_limits_default_set_and_count(path):
    assert db_limits.get_limits(path, "u1")["custom"] is False
    assert db_limits.set_limits(path, "u1", 2, 50) == {"daily_videos": 2, "daily_gemini": 50, "custom": True}
    ch = as_user(U1, db.create_channel, path, "Space")
    as_user(U1, db.create_job, path, ch["id"], "t", "English")
    assert db_limits.videos_today(path, "u1") == 1
    assert db_limits.check_video_quota(path, U1)["ok"] is True
    as_user(U1, db.create_job, path, ch["id"], "t2", "English")
    assert db_limits.check_video_quota(path, U1)["ok"] is False


def test_admin_unlimited_and_negative_rejected(path):
    assert db_limits.check_video_quota(path, {"id": "a", "role": "admin"})["limit"] is None
    with pytest.raises(ValueError):
        db_limits.set_limits(path, "u1", -1, 5)


def test_gemini_counter(path):
    db_limits.add_gemini(path, "u1")
    db_limits.add_gemini(path, "u1", 2)
    assert db_limits.gemini_today(path, "u1") == 3
    assert db_limits.gemini_today(path, "u2") == 0


def test_scheduler_skips_user_over_limit(path):
    c1 = as_user(U1, db.create_channel, path, "A", "space")
    c2 = as_user(U2, db.create_channel, path, "B", "space")
    for c in (c1, c2):
        db_production.set_channel_schedule(path, c["id"], 1, "09:00")
    db_limits.set_limits(path, "u1", 1, 50)
    as_user(U1, db.create_job, path, c1["id"], "t", "English")
    names = [c["name"] for c in db_production.scheduled_channels(path)]
    assert names == ["B"]


class FakeVerifier:
    def verify(self, jwt):
        return {"ujwt": U1}.get(jwt)


@pytest.fixture
def client(path):
    app = FastAPI()

    @app.post("/generate")
    def gen():
        return {"ok": True}

    install_limits(app, path)
    auth.install_auth(app, token="svc", verifier=FakeVerifier())
    return TestClient(app)


H = {"Authorization": "Bearer ujwt"}


def test_api_blocks_when_over_limit(client, path):
    db_limits.set_limits(path, "u1", 1, 50)
    assert client.post("/generate", headers=H).status_code == 200
    ch = as_user(U1, db.create_channel, path, "Space")
    as_user(U1, db.create_job, path, ch["id"], "t", "English")
    assert client.post("/generate", headers=H).status_code == 429


def test_service_not_limited_and_me_route(client, path):
    assert client.post("/generate", headers={"X-API-Key": "svc"}).status_code == 200
    assert client.get("/limits/me", headers={"X-API-Key": "svc"}).json() == {"unlimited": True}
    assert client.get("/limits/me", headers=H).json()["daily_videos"] == 5


def test_only_admin_sets_limits(client):
    body = {"daily_videos": 3, "daily_gemini": 10}
    assert client.put("/limits/u1", json=body, headers=H).status_code == 403
    r = client.put("/limits/u1", json=body, headers={"X-API-Key": "svc"})
    assert r.status_code == 200 and r.json()["daily_videos"] == 3
