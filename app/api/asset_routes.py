"""Asset Manager API: search, preview file, duplicate report. Sirf padhta hai, kuch delete nahi karta."""
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app.core.config import settings
from app.services import asset_dupes
from app.services import asset_index as ai
from app.services.voice_library import LIBRARY_DIR

TTL_SECONDS = 20
_cache = {}


def register_asset_routes(app: FastAPI, path, output_dir=None, music_dir=None, library_dir=None) -> None:
    out = Path(output_dir) if output_dir else Path(settings.output_dir)
    music = Path(music_dir) if music_dir else Path(settings.music_dir)
    lib = Path(library_dir) if library_dir else Path(LIBRARY_DIR)
    roots = [r.resolve() for r in (out, music, lib)]
    key = (str(out), str(music), str(path))

    def index(refresh=False):
        hit = _cache.get(key)
        if hit and not refresh and time.time() - hit[0] < TTL_SECONDS:
            return hit[1]
        items = ai.build_index(out, music, path)
        _cache[key] = (time.time(), items)
        return items

    @app.get("/assets")
    def list_assets(q: str = "", kind: str | None = None, source: str | None = None,
                    licensed: bool | None = None, limit: int = Query(100, ge=1, le=500),
                    refresh: bool = False):
        items = index(refresh)
        found = ai.search(items, q, kind or None, source or None, licensed, limit)
        rows = [dict(it, licensed=ai.is_licensed(it), human=ai.human_size(it["size"])) for it in found]
        return {"items": rows, "shown": len(rows), "total": len(items), "usage": ai.storage_usage(items)}

    @app.get("/assets/duplicates")
    def duplicates():
        return asset_dupes.find_duplicates(index())

    @app.get("/assets/file")
    def asset_file(p: str = Query(..., alias="path")):
        target = Path(p).resolve()
        if not any(r in target.parents for r in roots):
            raise HTTPException(403, "This file is outside the asset folders")
        if not target.is_file() or ai.kind_of(target) is None:
            raise HTTPException(404, "Media file not found")
        return FileResponse(str(target))