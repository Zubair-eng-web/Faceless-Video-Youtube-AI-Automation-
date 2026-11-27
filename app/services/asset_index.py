"""Task 111: asset library index (read-only).

lib_assets, output/runs aur assets/music ko ek jagah search/filter karne ke
liye. Koi file ya table nahi badalti. License sirf wo hai jo record mein
likha hai; "unknown" ka matlab hai ke license maloom nahi.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

KINDS = {
    "video": {".mp4", ".mov", ".webm", ".mkv"},
    "image": {".jpg", ".jpeg", ".png", ".webp"},
    "audio": {".mp3", ".wav", ".m4a", ".ogg", ".flac"},
}
SKIP_DIRS = ("chunk", "tmp", "temp", "cache", "__pycache__")
PATH_COLS = ("path", "file_path", "filepath", "file")
NAME_COLS = ("name", "filename", "original_name", "title")


def kind_of(path) -> str | None:
    ext = Path(str(path)).suffix.lower()
    for k, exts in KINDS.items():
        if ext in exts:
            return k
    return None


def human_size(n: int) -> str:
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024
    return "%d B" % n


def is_licensed(item: dict) -> bool:
    lic = str(item.get("license") or "").strip().lower()
    return bool(lic) and not lic.startswith("unknown") and not lic.startswith("unverified")


def _item(source, kind, name, path, size, license_text, mtime=0.0, ref=None) -> dict:
    return {"source": source, "kind": kind, "name": name, "path": str(path),
            "size": int(size or 0), "license": license_text or "unknown",
            "mtime": float(mtime or 0), "ref": ref}


def _scan_dir(root, source, license_for, max_files):
    items, root = [], Path(root)
    if not root.is_dir():
        return items
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not any(s in d.lower() for s in SKIP_DIRS)]
        for fn in filenames:
            k = kind_of(fn)
            if not k:
                continue
            fp = Path(dirpath) / fn
            try:
                st = fp.stat()
            except OSError:
                continue
            rel = fp.relative_to(root)
            items.append(_item(source, k, fn, fp, st.st_size, license_for(rel), st.st_mtime,
                               ref=str(rel.parts[0]) if rel.parts else None))
            if len(items) >= max_files:
                return items
    return items


def _run_license(rel) -> str:
    parts = [x.lower() for x in rel.parts]
    if "custom_assets" in parts:
        return "unknown (custom file: clips.json mein likha license dekhein)"
    if "segments" in parts or "clips" in parts:
        return "unknown (stock se bani segment/clip: clip credits dekhein)"
    if "audio" in parts or "narration" in parts:
        return "UNVERIFIED (Edge TTS voice)"
    if "music_gen" in parts:
        return "own work (project code se generate hui)"
    if "music" in parts:
        return "unknown (assets/music/LICENSES.md se milayen)"
    return "own output (derived: stock/TTS ke terms lagu)"


def _db_assets(db_path):
    items = []
    if not Path(db_path).exists():
        return items
    con = sqlite3.connect(db_path)
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(lib_assets)").fetchall()]
        if not cols:
            return items
        path_c = next((c for c in PATH_COLS if c in cols), None)
        name_c = next((c for c in NAME_COLS if c in cols), None)
        rows = con.execute("SELECT * FROM lib_assets").fetchall()
        for r in rows:
            d = dict(zip(cols, r))
            p = str(d.get(path_c) or "") if path_c else ""
            size = 0
            if p and Path(p).exists():
                try:
                    size = Path(p).stat().st_size
                except OSError:
                    size = 0
            kind = str(d.get("kind") or kind_of(p) or "other").lower()
            name = str(d.get(name_c) or Path(p).name or "asset")
            items.append(_item("library", kind, name, p, size, d.get("license"), 0, ref=d.get("id")))
    except sqlite3.Error:
        return items
    finally:
        con.close()
    return items


def build_index(output_dir="output", music_dir="assets/music", db_path="data/app.db", max_files=20000) -> list[dict]:
    items = _db_assets(db_path)
    items += _scan_dir(Path(output_dir) / "runs", "run", _run_license, max_files)
    items += _scan_dir(music_dir, "music",
                       lambda rel: "assets/music/LICENSES.md dekhein", max_files)
    return items


def search(items, query="", kind=None, source=None, licensed=None, limit=100) -> list[dict]:
    tokens = [t for t in str(query or "").lower().split() if t]
    out = []
    for it in items:
        if kind and it["kind"] != kind:
            continue
        if source and it["source"] != source:
            continue
        if licensed is not None and is_licensed(it) != licensed:
            continue
        hay = (it["name"] + " " + it["path"] + " " + it["license"]).lower()
        if all(t in hay for t in tokens):
            out.append(it)
    out.sort(key=lambda i: i["mtime"], reverse=True)
    return out[:limit]


def storage_usage(items) -> dict:
    by_kind: dict[str, dict] = {}
    by_source: dict[str, dict] = {}
    total = 0
    for it in items:
        total += it["size"]
        for bucket, key in ((by_kind, it["kind"]), (by_source, it["source"])):
            b = bucket.setdefault(key, {"count": 0, "bytes": 0})
            b["count"] += 1
            b["bytes"] += it["size"]
    return {"count": len(items), "bytes": total, "human": human_size(total),
            "by_kind": by_kind, "by_source": by_source,
            "unlicensed": sum(1 for i in items if not is_licensed(i))}