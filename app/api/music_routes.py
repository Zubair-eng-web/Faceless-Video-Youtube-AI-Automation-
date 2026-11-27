"""Licensed music-library browsing, recommendation, and local audio preview."""
import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app.core.config import settings
from app.services import music


def register_music_routes(app: FastAPI, music_dir=None) -> None:
    root = Path(music_dir) if music_dir else Path(settings.music_dir)

    @app.get("/music/library")
    def music_library(q: str = "", category: str | None = None):
        items = music.library_tracks(root)
        if category:
            items = [item for item in items if category in item.get("categories", [])]
        terms = [term.casefold() for term in q.split() if term]
        if terms:
            def matches(item):
                values = [str(item.get(key) or "") for key in ("title", "artist", "description", "license")]
                values.extend(item.get("categories", []))
                haystack = " ".join(values).casefold()
                return all(term in haystack for term in terms)

            items = [item for item in items if matches(item)]
        public_items = [{key: value for key, value in item.items() if key != "path"} for item in items]
        return {"items": public_items, "categories": music.CATEGORIES, "total": len(public_items)}

    @app.get("/music/recommend")
    def music_recommend(text: str = Query("", max_length=10000)):
        result = music.recommend_track(root, text)
        if result is None:
            raise HTTPException(404, "No licensed background music is available")
        return result

    @app.get("/music/file")
    def music_file(track_id: str = Query(..., alias="id")):
        try:
            path = music.path_for_track(root, track_id)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(str(path), media_type=media_type, filename=path.name)
