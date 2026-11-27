from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core import db
from app.services import notifications as nf


def make(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    return path


def test_add_dedupes_and_validates_level(tmp_path):
    path = make(tmp_path)
    assert nf.add(path, "error", "A", key="k1") is True
    assert nf.add(path, "error", "A", key="k1") is False
    assert nf.add(path, "bogus", "B") is True
    assert {i["level"] for i in nf.list_items(path)} == {"error", "info"}


def test_read_and_clear(tmp_path):
    path = make(tmp_path)
    nf.add(path, "info", "one")
    nf.add(path, "info", "two")
    assert nf.unread_count(path) == 2
    first = nf.list_items(path)[-1]["id"]
    assert nf.mark_read(path, first) is True
    assert nf.mark_read(path, 9999) is False
    assert nf.unread_count(path) == 1
    assert nf.mark_all_read(path) == 1
    assert nf.clear_read(path) == 2
    assert nf.list_items(path) == []


def test_sync_from_failed_video_once(tmp_path):
    path = make(tmp_path)
    vid = db.create_job(path, None, "space facts", "English")
    db.fail_video(path, vid, "boom")
    assert nf.sync_from_videos(path) == 1
    assert nf.sync_from_videos(path) == 0
    item = nf.list_items(path)[0]
    assert item["level"] == "error" and "boom" in item["message"]


def test_routes(tmp_path):
    path = make(tmp_path)
    vid = db.create_job(path, None, "topic x", "English")
    db.fail_video(path, vid, "bad")
    client = TestClient(create_app(db_path=path))
    body = client.get("/notifications").json()
    assert body["unread"] == 1 and body["items"][0]["source"] == "video"
    nid = body["items"][0]["id"]
    assert client.post("/notifications/%s/read" % nid).status_code == 200
    assert client.post("/notifications/9999/read").status_code == 404
    assert client.get("/notifications/unread-count").json()["unread"] == 0
    assert client.get("/notifications?unread_only=true").json()["items"] == []
    assert client.post("/notifications/read-all").json()["marked"] == 0
    assert client.post("/notifications/clear-read").json()["deleted"] == 1