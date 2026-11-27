import os
import pytest

from app.core import db
from app.services import projects as P


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "t.db"
    db.init_db(p)
    return p


def test_bucket_mapping():
    assert P.bucket_of("queued") == "processing"
    assert P.bucket_of("failed") == "failed"
    assert P.bucket_of("rejected") == "failed"
    assert P.bucket_of("published") == "completed"
    assert P.bucket_of("draft") == "draft"


def test_list_merges_videos_and_drafts(path):
    db.create_job(path, None, "Moon facts", "English")
    P.create_draft(path, "", "short", "Mars idea", "Urdu", 40, 10, None)
    rows = P.list_projects(path)
    assert {r["type"] for r in rows} == {"video", "draft"}
    assert {r["ref"] for r in rows} == {"v1", "d1"}


def test_search_bucket_and_kind_filters(path):
    db.create_job(path, None, "Moon facts", "English")
    P.create_draft(path, "", "long", "Mars documentary", "English", 40, 12, None)
    assert [r["ref"] for r in P.list_projects(path, q="mars")] == ["d1"]
    assert [r["ref"] for r in P.list_projects(path, bucket="processing")] == ["v1"]
    assert [r["ref"] for r in P.list_projects(path, kind="long")] == ["d1"]
    assert P.list_projects(path, q="nothing-here") == []


def test_rename_video_and_draft(path):
    db.create_job(path, None, "Moon facts", "English")
    P.create_draft(path, "", "short", "Mars idea")
    assert P.rename(path, "v1", "  My   Moon  ") == "My Moon"
    P.rename(path, "d1", "Red planet")
    titles = {r["ref"]: r["title"] for r in P.list_projects(path)}
    assert titles == {"v1": "My Moon", "d1": "Red planet"}


def test_rename_errors(path):
    with pytest.raises(ValueError):
        P.rename(path, "v1", "   ")
    with pytest.raises(ValueError):
        P.rename(path, "x9", "ok")
    with pytest.raises(db.NotFoundError):
        P.rename(path, "v99", "ok")


def test_duplicate_video_creates_draft(path):
    db.create_job(path, None, "Moon facts", "Urdu")
    d = P.duplicate(path, "v1")
    assert d["type"] == "draft" and d["topic"] == "Moon facts" and d["language"] == "Urdu"
    assert d["title"].endswith("(copy)")
    again = P.duplicate(path, d["ref"])
    assert again["ref"] != d["ref"]


def test_draft_validation_and_delete(path):
    with pytest.raises(ValueError):
        P.create_draft(path, "", "short", "ab")
    with pytest.raises(ValueError):
        P.create_draft(path, "", "movie", "Good topic")
    d = P.create_draft(path, "", "short", "Good topic", seconds=500, minutes=99)
    assert d["seconds"] == 90 and d["minutes"] == 20.0
    P.delete_draft(path, d["id"])
    assert P.list_projects(path) == []
    with pytest.raises(db.NotFoundError):
        P.delete_draft(path, d["id"])


def test_kind_of_video_from_files(tmp_path):
    multi = tmp_path / "m"
    multi.mkdir()
    (multi / "multi_state.json").write_text("{}")
    longd = tmp_path / "l"
    longd.mkdir()
    (longd / "long_research.json").write_text("{}")
    assert P.kind_of_video({"run_dir": str(multi)}) == "multi"
    assert P.kind_of_video({"run_dir": str(longd)}) == "long"
    assert P.kind_of_video({"duration": 30}) == "short"
    assert P.kind_of_video({"duration": 600}) == "long"