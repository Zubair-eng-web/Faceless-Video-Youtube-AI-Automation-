from fastapi.testclient import TestClient

from app.api import auth as au
from app.api.main import create_app
from app.core import db, db_users

USERS = {
    "ta": {"id": "a", "email": "a@x.com", "email_confirmed_at": "1"},
    "tb": {"id": "b", "email": "b@x.com", "email_confirmed_at": "1"},
    "tadm": {"id": "m", "email": "adm@x.com", "email_confirmed_at": "1"},
}


def http(url, headers):
    r = USERS.get(headers["Authorization"].split(" ", 1)[1])
    return (200, r) if r else (401, {})


def make(tmp_path):
    p = tmp_path / "t.db"
    v = au.SupabaseVerifier("https://p.supabase.co", "anon", admin_emails=["adm@x.com"], http=http)
    app = create_app(db_path=p, auto_publish=False, auto_produce=False, api_token="", auth_verifier=v)
    return TestClient(app), p


def H(t):
    return {"Authorization": f"Bearer {t}"}


def new_channel(c, token, name="A"):
    r = c.post("/channels", json={"name": name, "niche": "space", "language": "English"}, headers=H(token))
    assert r.status_code == 201
    return r.json()["id"]


def owned_video(p, owner):
    vid = db.create_job(p, None, "t", "English")
    if owner:
        db_users.set_owner(p, "videos", vid, {"id": owner, "role": "user"})
    return vid


def test_channels_are_private(tmp_path):
    c, p = make(tmp_path)
    cid = new_channel(c, "ta")
    assert db.get_channel(p, cid)["user_id"] == "a"
    assert len(c.get("/channels", headers=H("ta")).json()) == 1
    assert c.get("/channels", headers=H("tb")).json() == []
    assert c.get(f"/channels/{cid}", headers=H("tb")).status_code == 404
    assert c.get(f"/channels/{cid}/branding", headers=H("tb")).status_code == 404
    assert len(c.get("/channels", headers=H("tadm")).json()) == 1


def test_videos_are_private(tmp_path):
    c, p = make(tmp_path)
    mine = owned_video(p, "a")
    legacy = owned_video(p, None)
    assert c.get(f"/videos/{mine}", headers=H("ta")).status_code == 200
    assert c.get(f"/videos/{mine}", headers=H("tb")).status_code == 404
    assert c.get(f"/videos/{legacy}", headers=H("ta")).status_code == 404
    assert c.get(f"/videos/{legacy}", headers=H("tadm")).status_code == 200
    assert [v["id"] for v in c.get("/videos", headers=H("ta")).json()] == [mine]
    assert c.get("/videos", headers=H("tb")).json() == []
    assert len(c.get("/videos", headers=H("tadm")).json()) == 2


def test_other_user_cannot_act_on_video(tmp_path):
    c, p = make(tmp_path)
    mine = owned_video(p, "a")
    for method, url in (("delete", f"/videos/{mine}"), ("post", f"/videos/{mine}/approve"),
                        ("post", f"/videos/{mine}/publish"), ("get", f"/videos/{mine}/download")):
        assert getattr(c, method)(url, headers=H("tb")).status_code == 404
    assert db.get_video(p, mine) is not None


def test_stats_are_scoped(tmp_path):
    c, p = make(tmp_path)
    owned_video(p, "a")
    owned_video(p, None)
    assert c.get("/stats", headers=H("ta")).json()["total"] == 1
    assert c.get("/stats", headers=H("tb")).json()["total"] == 0
    assert c.get("/stats", headers=H("tadm")).json()["total"] == 2


def test_series_are_private(tmp_path):
    c, _ = make(tmp_path)
    assert c.post("/series", json={"name": "S1"}, headers=H("ta")).status_code == 201
    assert len(c.get("/series", headers=H("ta")).json()) == 1
    assert c.get("/series", headers=H("tb")).json() == []


def test_settings_admin_only(tmp_path):
    c, _ = make(tmp_path)
    assert c.get("/settings/app", headers=H("ta")).status_code == 403
    assert c.get("/settings/app", headers=H("tadm")).status_code == 200


def test_users_are_recorded(tmp_path):
    c, p = make(tmp_path)
    c.get("/stats", headers=H("ta"))
    assert db_users.get_user(p, "a")["email"] == "a@x.com"
