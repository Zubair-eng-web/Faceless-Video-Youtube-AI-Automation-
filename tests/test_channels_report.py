from scripts.channels_report import summarize


def test_summary_counts_and_missing():
    chans = [{"id": 1, "name": "A", "daily_videos": 3}, {"id": 2, "name": "B", "daily_videos": 4}]
    r = summarize(chans, lambda i: i == 1, upload_limit=5)
    assert r["missing"] == [2]
    assert r["planned"] == 7
    assert r["quota_uploads"] == 6
    assert r["over_quota"] and r["over_limit"]


def test_summary_within_limits():
    chans = [{"id": 1, "name": "A", "daily_videos": 2}]
    r = summarize(chans, lambda i: True, upload_limit=5)
    assert r["missing"] == []
    assert not r["over_quota"] and not r["over_limit"]
