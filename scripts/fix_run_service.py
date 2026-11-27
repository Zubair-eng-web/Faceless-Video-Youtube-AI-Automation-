import shutil
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "scripts" / "run_service.ps1"
t = p.read_text(encoding="utf-8")
old = '"app.api.main:create_app","--factory","--port","8000"'
if t.count(old) != 1:
    print("[FAIL] pattern nahi mila. Kuch nahi badla.")
    raise SystemExit(1)
(p.parent.parent / "output").mkdir(exist_ok=True)
shutil.copy(p, p.parent.parent / "output" / "run_service.bak")
p.write_text(t.replace(old, '"app.api.main:create_app","--factory","--port","8000","--no-use-colors"'), encoding="utf-8")
print("[OK] run_service.ps1 patch ho gayi")
