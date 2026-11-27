from app.core import db, db_users

ADMIN = {"id": "a1", "email": "a@x.com", "role": "admin"}
U1 = {"id": "u1", "email": "u@x.com", "role": "user"}
U2 = {"id": "u2", "email": "v@x.com", "role": "user"}


def test_migration_adds_user_id_and_keeps_old_rows(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    ch = db.create_channel(p, "Old", "space")
    vid = db.create_job(p, ch["id"], "t", "English")
    assert db.get_channel(p, ch["id"])["user_id"] is None
    assert db.get_video(p, vid)["user_id"] is None
    db.init_db(p)  # dobara chalane se kuch nahi bigarta
    assert db.get_video(p, vid)["topic"] == "t"


def test_ensure_user_upserts(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    db_users.ensure_user(p, U1)
    db_users.ensure_user(p, {**U1, "email": "new@x.com"})
    assert db_users.get_user(p, "u1")["email"] == "new@x.com"
    assert len(db_users.list_users(p)) == 1


def test_service_user_not_stored(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    db_users.ensure_user(p, {"id": "service", "role": "admin"})
    assert db_users.list_users(p) == []


def test_visibility_rules():
    legacy = {"user_id": None}
    mine = {"user_id": "u1"}
    assert db_users.can_see(legacy, ADMIN) and db_users.can_see(mine, ADMIN)
    assert db_users.can_see(mine, U1) and not db_users.can_see(mine, U2)
    assert not db_users.can_see(legacy, U1)
    assert not db_users.can_see(mine, None)
    assert db_users.owner_filter(ADMIN) is None and db_users.owner_filter(U1) == "u1"


def test_set_owner(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    vid = db.create_job(p, None, "t", "English")
    db_users.set_owner(p, "videos", vid, ADMIN)
    assert db.get_video(p, vid)["user_id"] is None
    db_users.set_owner(p, "videos", vid, U1)
    assert db.get_video(p, vid)["user_id"] == "u1"
