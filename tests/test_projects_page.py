from dashboard import projects_page as pp


def row(**kw):
    base = {"id": 5, "type": "video", "status": "failed", "kind": "short", "bucket": "failed"}
    base.update(kw)
    return base


def test_resume_target_by_kind_and_status():
    assert pp.resume_target(row())[1] == "/videos/5/redo"
    assert pp.resume_target(row(kind="long"))[1] == "/videos/5/long/resume"
    assert pp.resume_target(row(kind="multi"))[1] == "/videos/5/multi/resume"
    assert pp.resume_target(row(status="publish_failed"))[1] == "/videos/5/retry-publish"


def test_can_resume_and_cancel():
    assert pp.can_resume(row()) and not pp.can_resume(row(status="ready"))
    assert pp.can_cancel(row(status="queued")) and not pp.can_cancel(row())
    assert not pp.can_resume(row(type="draft", status="draft"))


def test_counts_and_pick():
    rows = [row(bucket="failed"), row(bucket="draft", type="draft"), row(bucket="failed")]
    c = pp.bucket_counts(rows)
    assert c["all"] == 3 and c["failed"] == 2 and c["draft"] == 1 and c["processing"] == 0
    assert len(pp.pick_rows(rows, "failed")) == 2 and len(pp.pick_rows(rows, "all")) == 3