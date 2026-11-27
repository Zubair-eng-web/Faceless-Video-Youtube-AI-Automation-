"""Steps log ko Step number ke hisaab se tarteeb mein rakhna: python -m scripts.sort_steps_log. Sirf README.md ka steps log badalta hai."""
from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
END = "<!-- STEPS-LOG-END -->"
HEAD = re.compile(r"^### Step (\d+)([a-z]?)\b")


def sort_log(text: str) -> tuple[str, int]:
    nl = "\r\n" if "\r\n" in text else "\n"
    t = text.replace("\r\n", "\n")
    m = re.search(r"^### Step \d+", t, re.M)
    e = t.find(END)
    if not m or e < 0 or e < m.start():
        raise SystemExit("Steps log ke markers nahi mile, kuch nahi badla")
    region = t[m.start():e]
    parts = [p for p in re.split(r"(?m)^(?=### )", region) if p.strip()]
    groups, pending = [], []
    for p in parts:
        h = HEAD.match(p)
        if h:
            groups.append((int(h.group(1)), h.group(2) or "~", pending + [p]))
            pending = []
        else:
            pending.append(p)
    groups.sort(key=lambda g: (g[0], g[1]))
    blocks = [b for g in groups for b in g[2]] + pending
    new_region = "".join(b.rstrip() + "\n\n" for b in blocks)
    if sorted(region.split()) != sorted(new_region.split()):
        raise SystemExit("Safety check fail: lafz ghat/barh gaye, kuch nahi badla")
    out = t[:m.start()] + new_region + t[e:]
    return out.replace("\n", nl), len(groups)


def main() -> int:
    p = ROOT / "README.md"
    old = p.read_bytes().decode("utf-8")
    new, n = sort_log(old)
    if new == old:
        print(f"Steps log pehle se tarteeb mein hai ({n} steps)")
        return 0
    bk = ROOT / "data" / "backups"
    bk.mkdir(parents=True, exist_ok=True)
    shutil.copy(p, bk / f"README_before_sort_{datetime.now():%Y%m%d_%H%M%S}.md")
    p.write_bytes(new.encode("utf-8"))
    nums = [int(x) for x in re.findall(r"^### Step (\d+)", new, re.M)]
    ok = all(b >= a for a, b in zip(nums, nums[1:]))
    print(f"Steps log sort ho gaya ({n} steps). Tarteeb theek: {ok}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())