from app.services import asset_index as ai


def test_run_folder_licenses(tmp_path):
    r = tmp_path / "output" / "runs" / "r1"
    for d in ("segments", "audio", "music_gen", "music"):
        (r / d).mkdir(parents=True)
    (r / "segments" / "s1.mp4").write_bytes(b"1")
    (r / "audio" / "a.mp3").write_bytes(b"1")
    (r / "music_gen" / "m.wav").write_bytes(b"1")
    (r / "music" / "x.mp3").write_bytes(b"1")
    (r / "video.mp4").write_bytes(b"1")
    items = {i["name"]: i for i in ai.build_index(
        str(tmp_path / "output"), str(tmp_path / "nomusic"), str(tmp_path / "n.db"))}
    assert not ai.is_licensed(items["s1.mp4"])
    assert not ai.is_licensed(items["a.mp3"])
    assert ai.is_licensed(items["m.wav"])
    assert not ai.is_licensed(items["x.mp3"])
    assert ai.is_licensed(items["video.mp4"])


def test_library_page_helpers():
    from dashboard import library_page as lp
    out, music, db = lp._asset_paths()
    assert all(isinstance(x, str) and x for x in (out, music, db))
    assert callable(lp.page_library) and callable(lp._videos_tab)