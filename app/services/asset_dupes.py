"""Duplicate files ki report (sirf padhta hai). Pehle size, phir SHA-256 se confirm."""
import hashlib


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def find_duplicates(items, max_hash=300, hash_fn=sha256_file):
    by_size = {}
    for it in items:
        if it.get("size", 0) > 0 and it.get("path"):
            by_size.setdefault(it["size"], set()).add(it["path"])
    candidates = sorted(((s, sorted(ps)) for s, ps in by_size.items() if len(ps) > 1), key=lambda x: -x[0])
    groups, checked, truncated = [], 0, False
    for size, paths in candidates:
        if checked + len(paths) > max_hash:
            truncated = True
            break
        by_hash = {}
        for p in paths:
            checked += 1
            try:
                by_hash.setdefault(hash_fn(p), []).append(p)
            except OSError:
                continue
        for h, ps in by_hash.items():
            if len(ps) > 1:
                groups.append({"hash": h, "size": size, "paths": ps, "wasted": size * (len(ps) - 1)})
    groups.sort(key=lambda g: -g["wasted"])
    return {"groups": groups, "wasted": sum(g["wasted"] for g in groups), "checked": checked,
            "truncated": truncated}