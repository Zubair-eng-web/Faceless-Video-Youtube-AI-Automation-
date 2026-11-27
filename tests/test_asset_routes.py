from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.asset_routes import register_asset_routes
from app.core import db
from app.services import asset_dupes


def make(tmp_path):
    path = tmp_path / "app.db"
    db.init_db(path)
    out, music, lib = tmp_path / "out", tmp_path / "music", tmp_path / "lib"
    for d in (out / "runs" / "r1" / "segments", out / "runs" / "r2" / "segments", music, lib):
        d.mkdir(parents=True)
    (out / "runs" / "r1" / "segments" / "a.mp4").write_bytes(b"same-bytes-1234")
    (out / "runs" / "r2" / "segments" / "b.mp4").write_bytes(b"same-bytes-1234")
    (out / "runs" / "r2" / "segments" / "c.mp4").write_bytes(b"other-bytes-123")
    (music / "song.mp3").write_bytes(b"music!")
    (out / "runs" / "r1" / "notes.txt").write_text("not media", encoding="utf-8")
    app = FastAPI()
    register_asset_routes(app, path, output_dir=out, music_dir=music, library_dir=lib)
    return out, music, TestClient(app)


def test_list_filters_and_usage(tmp_path):
    _, _, c = make(tmp_path)
    d = c.get("/assets?refresh=true").json()
    names = sorted(i["name"] for i in d["items"])
    assert names == ["a.mp4", "b.mp4", "c.mp4", "song.mp3"]
    assert d["usage"]["count"] == 4 and d["total"] == 4
    assert [i["name"] for i in c.get("/assets?kind=audio").json()["items"]] == ["song.mp3"]
    assert {i["source"] for i in c.get("/assets?source=run").json()["items"]} == {"run"}
    assert [i["name"] for i in c.get("/assets?q=b.mp4").json()["items"]] == ["b.mp4"]
    assert all(i["licensed"] is False for i in c.get("/assets?source=run").json()["items"])


def test_file_preview_only_inside_roots(tmp_path):
    out, _, c = make(tmp_path)
    ok = c.get("/assets/file", params={"path": str(out / "runs" / "r1" / "segments" / "a.mp4")})
    assert ok.status_code == 200 and ok.content == b"same-bytes-1234"
    outside = tmp_path / "secret.mp4"
    outside.write_bytes(b"x")
    assert c.get("/assets/file", params={"path": str(outside)}).status_code == 403
    assert c.get("/assets/file", params={"path": str(out / ".." / "secret.mp4")}).status_code == 403


def test_file_preview_rejects_non_media_and_missing(tmp_path):
    out, _, c = make(tmp_path)
    assert c.get("/assets/file", params={"path": str(out / "runs" / "r1" / "notes.txt")}).status_code == 404
    assert c.get("/assets/file", params={"path": str(out / "runs" / "nope.mp4")}).status_code == 404


def test_duplicates_route_reports_without_deleting(tmp_path):
    out, _, c = make(tmp_path)
    d = c.get("/assets/duplicates").json()
    assert len(d["groups"]) == 1
    names = sorted(p.split("segments")[-1].strip("\\/") for p in d["groups"][0]["paths"])
    assert names == ["a.mp4", "b.mp4"] and d["groups"][0]["wasted"] == 15
    assert (out / "runs" / "r1" / "segments" / "a.mp4").exists() and (out / "runs" / "r2" / "segments" / "b.mp4").exists()


def test_dupes_service_splits_same_size_different_content_and_limit(tmp_path):
    items = [{"size": 5, "path": "x"}, {"size": 5, "path": "y"}, {"size": 5, "path": "z"}]
    hashes = {"x": "h1", "y": "h1", "z": "h2"}
    r = asset_dupes.find_duplicates(items, hash_fn=lambda p: hashes[p])
    assert [sorted(g["paths"]) for g in r["groups"]] == [["x", "y"]]
    limited = asset_dupes.find_duplicates(items, max_hash=2, hash_fn=lambda p: hashes[p])
    assert limited["truncated"] is True and limited["groups"] == []


def test_main_registers_asset_routes():
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / "app" / "api" / "main.py").read_text(encoding="utf-8-sig")
    assert "register_asset_routes" in src