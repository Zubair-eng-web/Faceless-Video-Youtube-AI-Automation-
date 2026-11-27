import sqlite3

from app.services import asset_index as ai


def build(tmp_path):
    runs = tmp_path / "output" / "runs" / "r1"
    (runs / "clips").mkdir(parents=True)
    (runs / "chunks").mkdir()
    (runs / "video.mp4").write_bytes(b"v" * 2048)
    (runs / "thumbnail.jpg").write_bytes(b"t" * 100)
    (runs / "clips" / "clip1.mp4").write_bytes(b"c" * 500)
    (runs / "chunks" / "chunk_01.mp4").write_bytes(b"x" * 500)
    (runs / "notes.json").write_text("{}")
    music = tmp_path / "music"
    music.mkdir()
    (music / "Snowfall.mp3").write_bytes(b"m" * 300)
    db = str(tmp_path / "a.db")
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE lib_assets (id INTEGER PRIMARY KEY, kind TEXT, name TEXT, path TEXT, license TEXT)")
    pic = tmp_path / "logo.png"
    pic.write_bytes(b"p" * 50)
    con.execute("INSERT INTO lib_assets (kind,name,path,license) VALUES ('image','Logo',?, 'CC0')", (str(pic),))
    con.commit()
    con.close()
    return ai.build_index(str(tmp_path / "output"), str(music), db)


def test_index_sources_and_skips(tmp_path):
    items = build(tmp_path)
    names = {i["name"] for i in items}
    assert {"video.mp4", "thumbnail.jpg", "clip1.mp4", "Snowfall.mp3", "Logo"} <= names
    assert "chunk_01.mp4" not in names and "notes.json" not in names


def test_search_filters(tmp_path):
    items = build(tmp_path)
    assert [i["name"] for i in ai.search(items, "logo")] == ["Logo"]
    assert all(i["kind"] == "video" for i in ai.search(items, kind="video"))
    assert all(i["source"] == "music" for i in ai.search(items, source="music"))


def test_licensed_filter(tmp_path):
    items = build(tmp_path)
    licensed = {i["name"] for i in ai.search(items, licensed=True)}
    unlicensed = {i["name"] for i in ai.search(items, licensed=False)}
    assert "Logo" in licensed and "video.mp4" in licensed
    assert "clip1.mp4" in unlicensed


def test_storage_usage(tmp_path):
    u = ai.storage_usage(build(tmp_path))
    assert u["count"] == 5
    assert u["bytes"] == 2048 + 100 + 500 + 300 + 50
    assert u["by_kind"]["video"]["count"] == 2
    assert u["unlicensed"] >= 1


def test_missing_everything(tmp_path):
    assert ai.build_index(str(tmp_path / "x"), str(tmp_path / "y"), str(tmp_path / "z.db")) == []


def test_human_size():
    assert ai.human_size(512) == "512 B"
    assert ai.human_size(2048) == "2.0 KB"