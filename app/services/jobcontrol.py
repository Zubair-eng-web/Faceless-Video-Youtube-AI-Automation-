"""Job control: cancel flag, ek waqt mein ek AI kaam, disk/file/CPU/memory ki hadd, temp safai.
Hadein .env se (settings): MIN_FREE_DISK_GB, MAX_FILE_MB, MAX_CPU_PERCENT, MAX_MEMORY_PERCENT, TEMP_MAX_AGE_DAYS."""
import shutil
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from app.core.config import settings

try:  # optional: CPU/memory ke liye
    import psutil
except ImportError:  # pragma: no cover
    psutil = None

TEMP_SUFFIXES = (".tmp", ".part", ".partial")
TEMP_DIRS = {"tmp", "temp", "__tmp__"}


class JobBlocked(RuntimeError):
    """Kaam shuru nahi ho sakta (disk, file size, resource ya doosra AI kaam)."""


class JobCancelled(RuntimeError):
    """User ne kaam cancel kiya."""


_lock = threading.Lock()
_cancel_lock = threading.Lock()
_cancel: set = set()
_active = {"video_id": None, "since": None}


def _cfg(name: str, default: float) -> float:
    return float(getattr(settings, name, default))


def _existing(p) -> Path:
    p = Path(p)
    while not p.exists() and p.parent != p:
        p = p.parent
    return p


def disk_free_gb(path=None) -> float:
    return shutil.disk_usage(_existing(path or settings.output_dir)).free / 1024 ** 3


def check_disk(path=None, min_gb=None) -> None:
    need = _cfg("min_free_disk_gb", 2.0) if min_gb is None else float(min_gb)
    free = disk_free_gb(path)
    if free < need:
        raise JobBlocked(f"Disk par jagah kam hai: {free:.1f} GB free, kam az kam {need:g} GB chahiye")


def check_file_size(path, max_mb=None) -> None:
    limit = _cfg("max_file_mb", 2048.0) if max_mb is None else float(max_mb)
    p = Path(path)
    if p.is_file():
        mb = p.stat().st_size / 1024 ** 2
        if mb > limit:
            raise JobBlocked(f"File bohat badi hai: {mb:.0f} MB (hadd {limit:g} MB)")


def resource_snapshot() -> dict:
    if psutil is None:
        return {"cpu_percent": None, "memory_percent": None}
    try:
        return {"cpu_percent": float(psutil.cpu_percent(interval=0.2)),
                "memory_percent": float(psutil.virtual_memory().percent)}
    except Exception:  # noqa: BLE001 - monitoring fail ho to kaam na rukay
        return {"cpu_percent": None, "memory_percent": None}


def problems() -> list:
    out = []
    free, need = disk_free_gb(), _cfg("min_free_disk_gb", 2.0)
    if free < need:
        out.append(f"Disk par jagah kam hai: {free:.1f} GB free (kam az kam {need:g} GB)")
    snap = resource_snapshot()
    if snap["cpu_percent"] is not None and snap["cpu_percent"] > _cfg("max_cpu_percent", 95.0):
        out.append(f"CPU zyada masroof hai: {snap['cpu_percent']:.0f}%")
    if snap["memory_percent"] is not None and snap["memory_percent"] > _cfg("max_memory_percent", 90.0):
        out.append(f"Memory zyada istemal ho rahi hai: {snap['memory_percent']:.0f}%")
    return out


def assert_can_start() -> None:
    found = problems()
    if found:
        raise JobBlocked("; ".join(found))


def request_cancel(video_id: int) -> None:
    with _cancel_lock:
        _cancel.add(int(video_id))


def clear_cancel(video_id) -> None:
    if video_id is None:
        return
    with _cancel_lock:
        _cancel.discard(int(video_id))


def is_cancelled(video_id) -> bool:
    with _cancel_lock:
        return video_id is not None and int(video_id) in _cancel


def raise_if_cancelled(video_id) -> None:
    if is_cancelled(video_id):
        raise JobCancelled(f"Video {video_id} user ne cancel ki")


@contextmanager
def ai_job(video_id=None, wait: bool = True):
    """Ek waqt mein ek AI kaam. wait=False ho aur doosra chal raha ho to JobBlocked."""
    if not _lock.acquire(blocking=wait):
        raise JobBlocked("Ek AI kaam pehle se chal raha hai")
    _active.update(video_id=video_id, since=time.time())
    try:
        yield
    finally:
        _active.update(video_id=None, since=None)
        clear_cancel(video_id)
        _lock.release()


def status() -> dict:
    snap = resource_snapshot()
    with _cancel_lock:
        pending = sorted(_cancel)
    return {"busy": _lock.locked(), "active_video_id": _active["video_id"],
            "disk_free_gb": round(disk_free_gb(), 1), "min_free_disk_gb": _cfg("min_free_disk_gb", 2.0),
            "cpu_percent": snap["cpu_percent"], "memory_percent": snap["memory_percent"],
            "psutil": psutil is not None, "problems": problems(), "cancel_requested": pending}


def default_roots() -> list:
    return [Path(settings.output_dir), Path(settings.cache_dir)]


def _size(p: Path) -> int:
    try:
        if p.is_file():
            return p.stat().st_size
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    except OSError:
        return 0


def cleanup_temp(roots=None, max_age_days=None, dry_run: bool = True, now=None) -> dict:
    """Purani temp files (*.tmp, *.part, *.partial) aur tmp/temp folders. Sirf roots ke andar."""
    days = _cfg("temp_max_age_days", 7.0) if max_age_days is None else float(max_age_days)
    cutoff = (now or time.time()) - days * 86400
    files, dirs = [], []
    for root in (roots if roots is not None else default_roots()):
        root = Path(root)
        if not root.is_dir():
            continue
        for p in root.resolve().rglob("*"):
            try:
                if p.is_symlink():
                    continue
                if p.is_dir() and p.name.lower() in TEMP_DIRS and p.stat().st_mtime < cutoff:
                    dirs.append(p)
                elif p.is_file() and p.suffix.lower() in TEMP_SUFFIXES and p.stat().st_mtime < cutoff:
                    files.append(p)
            except OSError:
                continue
    dirs = [d for d in dirs if not any(o in d.parents for o in dirs)]
    files = [f for f in files if not any(d in f.parents for d in dirs)]
    total = sum(_size(p) for p in dirs + files)
    if not dry_run:
        for d in dirs:
            shutil.rmtree(d, ignore_errors=True)
        for f in files:
            try:
                f.unlink()
            except OSError:
                pass
    return {"dry_run": dry_run, "files": len(files), "dirs": len(dirs), "bytes": total,
            "mb": round(total / 1024 ** 2, 2), "paths": [str(p) for p in (dirs + files)[:50]]}