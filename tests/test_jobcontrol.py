import os
import time
from types import SimpleNamespace

import pytest

from app.services import jobcontrol as jc


def test_check_disk():
    with pytest.raises(jc.JobBlocked):
        jc.check_disk(min_gb=10 ** 9)
    jc.check_disk(min_gb=0)


def test_check_file_size(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"x" * 2048)
    jc.check_file_size(f, max_mb=1)
    with pytest.raises(jc.JobBlocked):
        jc.check_file_size(f, max_mb=0.001)
    jc.check_file_size(tmp_path / "missing.bin", max_mb=0.001)  # na ho to theek


def test_one_ai_job_at_a_time():
    with jc.ai_job(1):
        assert jc.status()["busy"] is True and jc.status()["active_video_id"] == 1
        with pytest.raises(jc.JobBlocked):
            with jc.ai_job(2, wait=False):
                pass
    assert jc.status()["busy"] is False
    with jc.ai_job(3, wait=False):
        pass


def test_cancel_flag_cleared_after_job():
    jc.request_cancel(7)
    assert jc.is_cancelled(7)
    with pytest.raises(jc.JobCancelled):
        jc.raise_if_cancelled(7)
    jc.clear_cancel(7)
    jc.raise_if_cancelled(7)
    with jc.ai_job(8):
        jc.request_cancel(8)
    assert not jc.is_cancelled(8)


def test_resource_limits(monkeypatch):
    fake = SimpleNamespace(cpu_percent=lambda interval=None: 99.0,
                           virtual_memory=lambda: SimpleNamespace(percent=10.0))
    monkeypatch.setattr(jc, "psutil", fake)
    with pytest.raises(jc.JobBlocked):
        jc.assert_can_start()
    ok = SimpleNamespace(cpu_percent=lambda interval=None: 5.0,
                         virtual_memory=lambda: SimpleNamespace(percent=10.0))
    monkeypatch.setattr(jc, "psutil", ok)
    assert jc.problems() == [] or "Disk" in jc.problems()[0]


def test_status_keys():
    s = jc.status()
    for k in ("busy", "disk_free_gb", "cpu_percent", "memory_percent", "psutil", "problems"):
        assert k in s


def test_cleanup_temp(tmp_path):
    old = time.time() - 10 * 86400
    a, b, keep = tmp_path / "a.tmp", tmp_path / "b.tmp", tmp_path / "keep.mp4"
    for f in (a, b, keep):
        f.write_bytes(b"12345")
    tdir = tmp_path / "run" / "tmp"
    tdir.mkdir(parents=True)
    (tdir / "x.bin").write_bytes(b"123")
    for p in (a, keep, tdir / "x.bin", tdir):
        os.utime(p, (old, old))
    dry = jc.cleanup_temp([tmp_path], max_age_days=7, dry_run=True)
    assert dry["files"] == 1 and dry["dirs"] == 1 and a.exists() and tdir.exists()
    real = jc.cleanup_temp([tmp_path], max_age_days=7, dry_run=False)
    assert real["bytes"] == 8
    assert not a.exists() and not tdir.exists() and b.exists() and keep.exists()