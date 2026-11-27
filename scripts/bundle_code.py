"""Code bundle: chune hue files (ya poora project) text files mein, chat mein bhejne ke liye. Secrets shamil nahi. Usage: python -m scripts.bundle_code [--tests] [--max-kb 150] [--out output/bundle] [path ...]"""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", "venv", "env", "node_modules", "__pycache__", ".git", ".pytest_cache", "output", "data",
             "assets", "docs", "dist", "build", "archive", "samples"}
EXTS = {".py", ".jsx", ".js", ".css", ".html", ".ps1", ".toml"}
NAMES = {"requirements.txt", "package.json"}
SECRET_NAME = re.compile(r"(^\.env(\..+)?$)|client_secret|\.pem$|\.key$", re.I)
REDACT = [re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
          re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
          re.compile(r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")]


def is_secret(f: Path) -> bool:
    return bool(SECRET_NAME.search(Path(f).name))


def redact(text: str) -> tuple[str, int]:
    total = 0
    for rx in REDACT:
        text, n = rx.subn("***REDACTED***", text)
        total += n
    return text, total


def allowed(f: Path, tests: bool, explicit: bool) -> bool:
    if is_secret(f):
        return False
    if explicit:
        return True
    parts = f.relative_to(ROOT).parts[:-1]
    if any(p in SKIP_DIRS or p.startswith("backups") for p in parts):
        return False
    if "tests" in parts and not tests:
        return False
    return f.suffix.lower() in EXTS or f.name in NAMES


def collect(paths: list[str], tests: bool) -> list[Path]:
    targets = [(ROOT / p).resolve() for p in paths] if paths else [ROOT]
    files, seen = [], set()
    for t in targets:
        if t != ROOT and ROOT not in t.parents:
            print(f"Project ke bahar: {t}")
            continue
        if t.is_file():
            cand, explicit = [t], True
        elif t.is_dir():
            cand, explicit = sorted(t.rglob("*")), False
        else:
            print(f"Nahi mila: {t}")
            continue
        for f in cand:
            if f.is_file() and f not in seen and allowed(f, tests, explicit):
                seen.add(f)
                files.append(f)
    return files


def make_parts(files: list[Path], max_bytes: int) -> tuple[list[list[str]], int, int]:
    parts, cur, size, hidden = [], [], 0, 0
    for f in files:
        text, n = redact(f.read_text(encoding="utf-8", errors="replace"))
        hidden += n
        block = f"===== {f.relative_to(ROOT)} =====\n{text.rstrip()}\n\n"
        b = len(block.encode("utf-8"))
        if cur and size + b > max_bytes:
            parts.append(cur)
            cur, size = [], 0
        cur.append(block)
        size += b
    if cur:
        parts.append(cur)
    return parts, len(files), hidden


def main() -> None:
    ap = argparse.ArgumentParser(description="Code ko text bundle mein jama karna.")
    ap.add_argument("paths", nargs="*", help="files ya folders (khali ho to poora project)")
    ap.add_argument("--tests", action="store_true", help="tests/ bhi shamil karein")
    ap.add_argument("--max-kb", type=int, default=150, help="ek bundle file ki hadd (KB)")
    ap.add_argument("--out", default="output/bundle")
    a = ap.parse_args()
    files = collect(a.paths, a.tests)
    if not files:
        print("Koi file nahi mili.")
        return
    parts, count, hidden = make_parts(files, a.max_kb * 1024)
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("bundle_*.txt"):
        old.unlink()
    for i, blocks in enumerate(parts, start=1):
        f = out / f"bundle_{i:02d}.txt"
        f.write_text("".join(blocks), encoding="utf-8")
        print(f"{f}  ({f.stat().st_size // 1024} KB, {len(blocks)} files)")
    print(f"Total {count} files, {len(parts)} bundle(s). Secret jaisi {hidden} cheezein REDACTED.")
    print(f"Ye file(s) chat mein upload karein: {out}")


if __name__ == "__main__":
    main()