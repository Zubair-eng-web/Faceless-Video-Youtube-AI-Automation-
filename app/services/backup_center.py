"""Backup & Recovery: DB aur config backup, history, restore (safety backup ke saath), retention.
maintenance.py nahi badla. Secrets (.env, tokens, client_secret.json) kabhi shamil nahi."""
import json
import os
import shutil
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path

from app.core.config import BASE_DIR, settings
from app.services import jobcontrol as jc

SECRET_NAMES = {".env", "client_secret.json"}
SECRET_PARTS = {"tokens"}
SECRET_SUFFIXES = (".pem", ".key", ".token")
CONFIG_ITEMS = (".env.example", "assets/branding", "docs/legal", "data/settings.json")
MAX_CONFIG_FILE = 5 * 1024 * 1024


class BackupError(RuntimeError):
    pass


def keep_count() -> int:
    try:
        return max(1, int(os.environ.get("BACKUP_KEEP", "7")))
    except ValueError:
        return 7


def backup_dir(base=None) -> Path:
    d = Path(base) if base else Path(settings.db_path).parent / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def is_secret(path) -> bool:
    p = Path(path)
    parts = {x.lower() for x in p.parts}
    return (p.name.lower() in SECRET_NAMES or p.name.lower().startswith(".env.") and p.name.lower() != ".env.example"
            or bool(parts & SECRET_PARTS) or p.suffix.lower() in SECRET_SUFFIXES)


def _stamp(now=datetime.now) -> str:
    return now().strftime("%Y%m%d_%H%M%S")


def _retain(d: Path, prefix: str, ext: str, keep: int) -> int:
    old = sorted(d.glob(f"{prefix}_*{ext}"))[:-keep]
    for f in old:
        f.unlink(missing_ok=True)
    return len(old)


def backup_database(db_path, base=None, label="manual", now=datetime.now) -> dict:
    src = Path(db_path)
    if not src.exists():
        raise BackupError(f"Database nahi mila: {src}")
    d = backup_dir(base)
    dest = d / f"db_{_stamp(now)}_{label}.db"
    s, t = sqlite3.connect(str(src)), sqlite3.connect(str(dest))
    try:
        s.backup(t)
    finally:
        t.close()
        s.close()
    if label != "pre-restore":
        _retain(d, "db", ".db", keep_count())
    return _info(dest, "database")


def backup_config(root=None, base=None, now=datetime.now) -> dict:
    root = Path(root) if root else BASE_DIR
    d = backup_dir(base)
    dest = d / f"config_{_stamp(now)}.zip"
    added, skipped = [], []
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for item in CONFIG_ITEMS:
            p = root / item
            files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()] if p.is_dir() else []
            for f in files:
                rel = f.relative_to(root)
                if is_secret(rel):
                    skipped.append(str(rel))
                    continue
                if f.stat().st_size > MAX_CONFIG_FILE:
                    skipped.append(str(rel) + " (badi file)")
                    continue
                z.write(f, str(rel).replace("\\", "/"))
                added.append(str(rel))
        z.writestr("MANIFEST.json", json.dumps({"created": now().isoformat(timespec="seconds"),
                                                "files": added, "skipped": skipped}, indent=2))
    _retain(d, "config", ".zip", keep_count())
    out = _info(dest, "config")
    out["files"] = len(added)
    return out


def _info(f: Path, kind: str) -> dict:
    st = f.stat()
    return {"name": f.name, "kind": kind, "size_mb": round(st.st_size / 1024 ** 2, 2),
            "created": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")}


def history(base=None) -> list:
    d = backup_dir(base)
    items = [_info(f, "database") for f in d.glob("db_*.db")] + [_info(f, "config") for f in d.glob("config_*.zip")]
    return sorted(items, key=lambda x: x["created"], reverse=True)


def disk_usage(base=None) -> dict:
    d = backup_dir(base)
    total = sum(f.stat().st_size for f in d.iterdir() if f.is_file())
    return {"backups_mb": round(total / 1024 ** 2, 2), "free_gb": round(jc.disk_free_gb(d), 1), "keep": keep_count()}


def _safe_name(name: str, base=None) -> Path:
    if not name or Path(name).name != name or not name.startswith("db_") or not name.endswith(".db"):
        raise BackupError("Sirf database backup (db_*.db) restore ho sakta hai")
    f = backup_dir(base) / name
    if not f.is_file():
        raise BackupError("Backup nahi mila")
    return f


def verify(f: Path) -> None:
    con = sqlite3.connect(str(f))
    try:
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        con.execute("SELECT name FROM sqlite_master LIMIT 1").fetchall()
    except sqlite3.DatabaseError as exc:
        raise BackupError("Backup kharab hai: " + str(exc)[:100]) from exc
    finally:
        con.close()
    if ok != "ok":
        raise BackupError("Backup integrity check fail")


def restore_database(db_path, name, base=None, now=datetime.now) -> dict:
    """Pehle backup verify, phir current DB ka pre-restore backup, phir restore."""
    if jc.status().get("busy"):
        raise BackupError("Ek AI kaam chal raha hai; khatam hone ke baad restore karein")
    f = _safe_name(name, base)
    verify(f)
    safety = backup_database(db_path, base, label="pre-restore", now=now)
    src, dst = sqlite3.connect(str(f)), sqlite3.connect(str(db_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return {"restored": name, "safety_backup": safety["name"]}


def recover_interrupted(db_path) -> dict:
    """'generating'/'publishing' me atke videos ko failed/publish_failed mark karna (Resume ke liye)."""
    if jc.status().get("busy"):
        raise BackupError("Ek AI kaam chal raha hai; abhi recover nahi ho sakta")
    con = sqlite3.connect(str(db_path))
    try:
        now = datetime.now().isoformat(timespec="seconds")
        a = con.execute("UPDATE videos SET status='failed', error='Interrupted; Resume karein', updated_at=? "
                        "WHERE status='generating'", (now,)).rowcount
        con.commit()
    finally:
        con.close()
    return {"recovered": a}