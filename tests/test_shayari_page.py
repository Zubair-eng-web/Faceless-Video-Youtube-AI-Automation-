from dashboard import shayari_page as page


def test_filters_only_shayari_runs(tmp_path):
    a = tmp_path / "a"
    a.mkdir()
    (a / "shayari_poem.json").write_text("{}", encoding="utf-8")
    b = tmp_path / "b"
    b.mkdir()
    vids = [{"id": 1, "run_dir": str(a)}, {"id": 2, "run_dir": str(b)}, {"id": 3, "run_dir": None}]
    assert [v["id"] for v in page.shayari_videos(vids)] == [1]


def test_label_has_id_status_title():
    assert page.video_label({"id": 7, "status": "ready", "title": "Raat"}) == "#7 | ready | Raat"