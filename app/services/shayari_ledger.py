"""Provenance ledger (Task 85): har asset ka source, license, model, prompt aur hash ek jagah.

Table CREATE IF NOT EXISTS se khud banti hai, purani migrations nahi chhedi jati.
"""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from app.services import shayari_core as core

ASSET_TYPES = ("text", "voice", "music", "image", "clip", "video", "thumbnail",
               "font", "caption", "model", "other")
UNKNOWN_LICENSES = {"", "unknown", "?", "n/a", "na", "none", "tbd"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS shayari_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER,
    run_dir TEXT,
    asset_type TEXT NOT NULL,
    name TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    license TEXT NOT NULL DEFAULT '',
    license_url TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    prompt TEXT NOT NULL DEFAULT '',
    params_json TEXT NOT NULL DEFAULT '{}',
    seed TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL DEFAULT '',
    cost_usd REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_shayari_ledger_video ON shayari_ledger(video_id);
CREATE INDEX IF NOT EXISTS idx_shayari_ledger_run ON shayari_ledger(run_dir);
"""


def _connect(db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def sha256_of(path) -> str:
    """File ka sha256. File na mile to khali string."""
    p = Path(path) if path else None
    if not p or not p.is_file():
        return ""
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def record_asset(db_path, asset_type, name, source="", license_name="", *, video_id=None, run_dir=None,
                 license_url="", model="", prompt="", params=None, seed=None, path=None, sha256="",
                 cost_usd=0.0, notes="", now=datetime.now) -> int:
    kind = (asset_type or "").strip().lower()
    if kind not in ASSET_TYPES:
        raise ValueError("asset_type galat hai. Maujood: " + ", ".join(ASSET_TYPES))
    label = (name or "").strip()
    if not label:
        raise ValueError("Asset ka naam zaroori hai")
    digest = sha256 or sha256_of(path)
    stamp = now().replace(microsecond=0).isoformat()
    with closing(_connect(db_path)) as con:
        cur = con.execute(
            "INSERT INTO shayari_ledger (video_id, run_dir, asset_type, name, source, license, license_url, "
            "model, prompt, params_json, seed, sha256, cost_usd, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (video_id, str(run_dir) if run_dir else None, kind, label, (source or "").strip(),
             (license_name or "").strip(), (license_url or "").strip(), (model or "").strip(), prompt or "",
             json.dumps(params or {}, ensure_ascii=False), "" if seed is None else str(seed), digest,
             float(cost_usd or 0), notes or "", stamp))
        con.commit()
        return int(cur.lastrowid)


def _row_out(row) -> dict:
    d = dict(row)
    try:
        d["params"] = json.loads(d.pop("params_json") or "{}")
    except ValueError:
        d["params"] = {}
    return d


def list_assets(db_path, video_id=None, run_dir=None) -> list[dict]:
    where, args = [], []
    if video_id is not None:
        where.append("video_id = ?")
        args.append(video_id)
    if run_dir is not None:
        where.append("run_dir = ?")
        args.append(str(run_dir))
    sql = "SELECT * FROM shayari_ledger"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id"
    with closing(_connect(db_path)) as con:
        return [_row_out(r) for r in con.execute(sql, args).fetchall()]


def unlicensed_assets(db_path, video_id=None, run_dir=None) -> list[dict]:
    """Jin assets ka license ya source maloom nahi."""
    bad = []
    for a in list_assets(db_path, video_id, run_dir):
        lic = (a["license"] or "").strip().lower()
        if lic in UNKNOWN_LICENSES or lic.startswith("unverified") or not (a["source"] or "").strip():
            bad.append(a)
    return bad


def summary(db_path, video_id=None, run_dir=None) -> dict:
    assets = list_assets(db_path, video_id, run_dir)
    by_type: dict[str, int] = {}
    for a in assets:
        by_type[a["asset_type"]] = by_type.get(a["asset_type"], 0) + 1
    bad = unlicensed_assets(db_path, video_id, run_dir)
    return {"total": len(assets), "by_type": by_type, "unlicensed": [a["name"] for a in bad],
            "cost_usd": round(sum(a["cost_usd"] for a in assets), 4)}


def export_json(db_path, run_dir, video_id=None, now=datetime.now) -> Path:
    """Run folder mein shayari_ledger.json likhta hai."""
    assets = list_assets(db_path, video_id=video_id) if video_id is not None \
        else list_assets(db_path, run_dir=run_dir)
    data = {"exported_at": now().replace(microsecond=0).isoformat(),
            "summary": summary(db_path, video_id=video_id) if video_id is not None
            else summary(db_path, run_dir=run_dir),
            "assets": assets}
    return core.write_json(Path(run_dir) / core.LEDGER_FILE, data)
