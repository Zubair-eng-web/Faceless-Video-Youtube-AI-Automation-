from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.video_routes import register_video_manage_routes
from app.core import db
from dashboard.api_client import ApiClient


def setup(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    out = tmp_path / "out"
    out.mkdir()
    app = FastAPI()
    register_video_manage_routes(app, p, output_dir=out)
    return TestClient(app), p, out


def make(p, status, run_dir=None, video_path=None):
    vid = db.create_job(p, None, "topic", "English")
    if status != "queued":
        db.transition(p, vid, status, {"queued"})
    if run_dir:
        db.set_run_dir(p, vid, str(run_dir))
    if video_path:
        with db.connect(p) as con:
            con.execute("UPDATE videos SET video_path=? WHERE id=?", (str(video_path), vid))
    return vid


def test_delete_removes_row_and_run_dir(tmp_path):
    c, p, out = setup(tmp_path)
    run = out / "runs" / "a"
    run.mkdir(parents=True)
    (run / "x.txt").write_text("1")
    vid = make(p, "ready", run_dir=run)
    r = c.delete(f"/videos/{vid}")
    assert r.status_code == 200 and r.json()["files_removed"] is True
    assert db.get_video(p, vid) is None and not run.exists()


def test_run_dir_outside_output_is_kept(tmp_path):
    c, p, out = setup(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    vid = make(p, "ready", run_dir=other)
    assert c.delete(f"/videos/{vid}").json()["files_removed"] is False
    assert other.exists() and db.get_video(p, vid) is None


def test_files_false_keeps_folder(tmp_path):
    c, p, out = setup(tmp_path)
    run = out / "r"
    run.mkdir()
    vid = make(p, "ready", run_dir=run)
    c.delete(f"/videos/{vid}?files=false")
    assert run.exists()


def test_busy_blocked(tmp_path):
    c, p, _ = setup(tmp_path)
    vid = make(p, "queued")
    assert c.delete(f"/videos/{vid}").status_code == 409
    assert db.get_video(p, vid) is not None


def test_published_needs_force(tmp_path):
    c, p, _ = setup(tmp_path)
    vid = make(p, "published")
    assert c.delete(f"/videos/{vid}").status_code == 409
    assert c.delete(f"/videos/{vid}?force=true").status_code == 200


def test_delete_missing_404(tmp_path):
    c, _, _ = setup(tmp_path)
    assert c.delete("/videos/999").status_code == 404


def test_download_gives_attachment(tmp_path):
    c, p, _ = setup(tmp_path)
    f = tmp_path / "v.mp4"
    f.write_bytes(b"abc")
    vid = make(p, "ready", video_path=f)
    r = c.get(f"/videos/{vid}/download")
    assert r.status_code == 200 and r.content == b"abc"
    assert "attachment" in r.headers["content-disposition"]


def test_download_missing_file_404(tmp_path):
    c, p, _ = setup(tmp_path)
    vid = make(p, "ready")
    assert c.get(f"/videos/{vid}/download").status_code == 404


class Resp:
    status_code = 200
    content = b""

    def json(self):
        return {}


class Fake:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return Resp()


def test_client_delete_and_download_url():
    f = Fake()
    cl = ApiClient("http://x", client=f, token="")
    cl.delete_video(3, force=True)
    assert f.calls[0][0] == "DELETE" and f.calls[0][1].endswith("/videos/3")
    assert f.calls[0][2]["params"]["force"] == "true"
    assert cl.download_url(3) == "http://x/videos/3/download"
    assert ApiClient("http://x", client=f, token="abc").download_url(3).endswith("/download?token=abc")


def test_download_suffix_allowed_by_auth():
    from app.api import auth
    assert "/download" in auth.FILE_SUFFIXES
