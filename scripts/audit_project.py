"""Task 100: project audit. Usage: python -m scripts.audit_project [--run-tests]
Sirf padhta hai (--run-tests par pytest chalata hai). Sirf docs/audit_report.md aur docs/code_surface.txt likhta hai."""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKGS = ["app", "dashboard", "scripts", "tests"]
SKIP = {".venv", "venv", "node_modules", "__pycache__", "output", "data", "archive", ".git", "frontend", "backups_local"}
HTTP = {"get", "post", "put", "delete", "patch"}
ENV_RE = re.compile(r"(?:getenv\(|environ\.get\(|environ\[)\s*[\"']([A-Z][A-Z0-9_]{2,})[\"']")


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig", errors="replace")


def py_files():
    for pkg in PKGS:
        base = ROOT / pkg
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.py")):
            if SKIP & set(p.relative_to(ROOT).parts):
                continue
            yield p


def module_path(mod: str):
    base = ROOT / mod.replace(".", "/")
    if base.with_suffix(".py").exists():
        return base.with_suffix(".py")
    if (base / "__init__.py").exists():
        return base / "__init__.py"
    if base.is_dir():
        return base
    return None


def defined_names(tree) -> set:
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                names.add((a.asname or a.name).split(".")[0])
    return names


def route_list(tree):
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                        and d.func.attr in HTTP and d.args
                        and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str)):
                    out.append((d.func.attr.upper(), d.args[0].value))
    return out


def section(txt: str, a: str, b: str) -> str:
    m = re.search(re.escape(a) + r"(.*?)" + re.escape(b), txt, re.S)
    return m.group(1) if m else ""


def main() -> int:
    report: list[str] = []
    summary: dict[str, int] = {}

    def sec(title: str, items: list[str], empty: str = "kuch nahi mila"):
        summary[title] = len(items)
        report.append(f"\n## {title} ({len(items)})\n")
        report.extend([f"- {i}" for i in items] if items else [f"- {empty}"])

    trees, errors, lines_of = {}, [], {}
    for p in py_files():
        txt = read(p)
        lines_of[p] = txt.count("\n") + 1
        try:
            trees[p] = ast.parse(txt)
        except SyntaxError as e:
            errors.append(f"{rel(p)}:{e.lineno} SyntaxError: {e.msg}")
    sec("Syntax errors", errors)

    defs = {p: defined_names(t) for p, t in trees.items()}
    bad_mod, bad_name = [], []
    for p, t in trees.items():
        for n in ast.walk(t):
            if isinstance(n, ast.ImportFrom) and n.level == 0 and n.module and n.module.split(".")[0] in PKGS:
                mp = module_path(n.module)
                if mp is None:
                    bad_mod.append(f"{rel(p)}:{n.lineno} module nahi mila: {n.module}")
                elif mp in defs and "__getattr__" not in defs[mp]:
                    for a in n.names:
                        if a.name != "*" and a.name not in defs[mp] and module_path(n.module + "." + a.name) is None:
                            bad_name.append(f"{rel(p)}:{n.lineno} '{a.name}' {n.module} mein nahi mila")
    sec("Tooti imports (module nahi mila)", bad_mod)
    sec("Shak wali imports (naam nahi mila, dynamic ho to theek)", bad_name)

    code_routes = set()
    for p, t in trees.items():
        if rel(p).startswith("app/api/"):
            code_routes.update(route_list(t))
    readme = read(ROOT / "README.md") if (ROOT / "README.md").exists() else ""
    doc_routes = set(re.findall(r"^\|\s*(GET|POST|PUT|DELETE|PATCH)\s*\|\s*(\S+)\s*\|", readme, re.M))
    sec("Routes: code mein hain, README mein nahi (prefix ho to noise)", [f"{m} {r}" for m, r in sorted(code_routes - doc_routes)])
    sec("Routes: README mein hain, code mein nahi (prefix ho to noise)", [f"{m} {r}" for m, r in sorted(doc_routes - code_routes)])

    used_env = {}
    for p in trees:
        if rel(p).startswith("tests/"):
            continue
        for v in ENV_RE.findall(read(p)):
            used_env.setdefault(v, rel(p))
    doc_env = set(re.findall(r"^\|\s*`([A-Z][A-Z0-9_]+)`\s*\|", readme, re.M)) | set(re.findall(r"`([A-Z][A-Z0-9_]{3,})`", readme))
    ex = ROOT / ".env.example"
    ex_env = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]*)=", read(ex), re.M)) if ex.exists() else set()
    sec("Env variables: code mein use, README table mein nahi", [f"{v} ({f})" for v, f in sorted(used_env.items()) if v not in doc_env])
    sec("Env variables: code mein use, .env.example mein nahi", [f"{v} ({f})" for v, f in sorted(used_env.items()) if v not in ex_env])

    rc = []
    done = re.findall(r"^\|\s*(\d+)\s*\|", section(readme, "<!-- DONE-START -->", "<!-- DONE-END -->"), re.M)
    todo = re.findall(r"^\|\s*(\d+)\s*\|", section(readme, "<!-- TODO-START -->", "<!-- TODO-END -->"), re.M)
    m = re.search(r"Complete:\s*(\d+)\s*\|\s*Remaining:\s*(\d+)\s*\|\s*Backlog:\s*(\d+)\*\*\s*\((\d+) planned tasks, (\d+)% complete\)", readme)
    if m:
        c, r_, b, tot, pct = map(int, m.groups())
        if c != len(done):
            rc.append(f"Progress Complete={c}, table mein DONE rows={len(done)}")
        if r_ != len(todo):
            rc.append(f"Progress Remaining={r_}, table mein TODO rows={len(todo)}")
        if tot != len(done) + len(todo) + b:
            rc.append(f"Progress planned={tot}, asal jod={len(done) + len(todo) + b}")
    else:
        rc.append("Progress block ka format nahi mila")
    s = re.search(r"Status:.*?(\d+) long-form upgrade tasks complete; (\d+) remaining", readme)
    if s and (int(s.group(1)) != len(done) or int(s.group(2)) != len(todo)):
        rc.append(f"Status line '{s.group(1)} complete; {s.group(2)} remaining' galat (asal {len(done)} / {len(todo)})")
    both = set(done) & set(todo)
    if both:
        rc.append(f"Ye tasks DONE aur TODO dono mein hain: {sorted(both)}")
    no_log = [n for n in done if not re.search(rf"### Step {n}[a-z]?\b", readme)]
    if no_log:
        rc.append(f"DONE tasks jin ka steps log entry nahi: {', '.join(no_log)}")
    order = [int(x) for x in re.findall(r"^### Step (\d+)", readme, re.M)]
    ooo = sum(1 for a, b2 in zip(order, order[1:]) if b2 < a)
    if ooo:
        rc.append(f"Steps log ki tarteeb {ooo} jagah bigdi hui hai")
    heads = re.findall(r"^### (Step [^:\n]+):", readme, re.M)
    if len(heads) != len(set(heads)):
        rc.append("Steps log mein ek hi heading do dafa hai")
    for phrase in ["abhi tayyar nahi", "sirf public publishing"]:
        if phrase in readme:
            rc.append(f"Shayad purana jumla: '{phrase}'")
    sec("README ki consistency", rc)

    allfiles = [p for p in ROOT.rglob("*") if p.is_file() and not (SKIP & set(p.relative_to(ROOT).parts))]
    junk = [rel(p) for p in allfiles if any(k in p.name for k in (".backup", ".bak", "before_fix", ".orig"))]
    sec("Backup/purani files (safai ke liye)", junk)
    big = [f"{rel(p)} ({n} lines)" for p, n in sorted(lines_of.items(), key=lambda x: -x[1]) if n > 700 and not rel(p).startswith("tests/")]
    sec("Bari files (700+ lines, todne ke qabil)", big)
    bare, todos = [], []
    for p, t in trees.items():
        for n in ast.walk(t):
            if isinstance(n, ast.ExceptHandler) and n.type is None:
                bare.append(f"{rel(p)}:{n.lineno}")
        if not rel(p).startswith("tests/"):
            k = len(re.findall(r"#\s*(TODO|FIXME|HACK|XXX)", read(p)))
            if k:
                todos.append(f"{rel(p)}: {k}")
    sec("Bare 'except:' (bugs chhupa sakta hai)", bare)
    sec("Code mein TODO/FIXME/HACK", todos)

    tests_txt = "\n".join(read(p) for p in trees if rel(p).startswith("tests/"))
    untested = [rel(p) for p in trees if rel(p).startswith("app/services/") and p.stem != "__init__" and p.stem not in tests_txt]
    sec("app/services ke modules jin ka naam kisi test mein nahi", untested)

    if "--run-tests" in sys.argv:
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=ROOT, capture_output=True, text=True, timeout=3000)
            ls = [x for x in r.stdout.splitlines() if x.strip()]
            fails = [x for x in ls if x.startswith("FAILED") or x.startswith("ERROR")]
            sec("Tests", [f"Natija: {ls[-1] if ls else '(koi output nahi)'}"] + fails[:50])
        except subprocess.TimeoutExpired:
            sec("Tests", ["Timeout: 50 minute mein khatam nahi hue"])
    else:
        report.append("\n(Tests nahi chalaye. Chalane ke liye: --run-tests)")

    surf = []
    for p, t in trees.items():
        r0 = rel(p)
        if not (r0.startswith("app/") or r0.startswith("dashboard/")):
            continue
        surf.append(f"## {r0}")
        for n in t.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_"):
                surf.append(f"def {n.name}({ast.unparse(n.args)})")
            elif isinstance(n, ast.ClassDef):
                surf.append(f"class {n.name}")
                for m2 in n.body:
                    if isinstance(m2, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m2.name.startswith("_"):
                        surf.append(f"    def {m2.name}({ast.unparse(m2.args)})")
        surf.append("")
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    head = f"# Audit report\n\nBani: {datetime.now():%Y-%m-%d %H:%M}. Sirf padhne wala audit, koi code nahi badla.\n"
    (docs / "audit_report.md").write_text(head + "\n".join(report) + "\n", encoding="utf-8")
    (docs / "code_surface.txt").write_text("\n".join(surf), encoding="utf-8")
    print(f"Python files: {len(trees)}")
    for k, v in summary.items():
        print(f"  {v:4d}  {k}")
    print("Report: docs/audit_report.md | Signatures: docs/code_surface.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())