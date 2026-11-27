"""Production preflight: python -m scripts.preflight [--port 8001]"""
import argparse
import shutil
import sys

import httpx

from app.core.config import settings

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8001)
a = ap.parse_args()
bad = 0


def line(ok, name, note=""):
    global bad
    bad += 0 if ok else 1
    print(f"  [{'OK' if ok else 'FAIL'}] {name}" + (f": {note}" if note else ""))


print("--- Tools ---")
for t in ("ffmpeg", "ffprobe"):
    line(bool(shutil.which(t)), t)
free = shutil.disk_usage(str(settings.output_dir)).free / 1e9
line(free > 10, "Disk free", f"{free:.0f} GB (kam az kam 10 GB)")
print("--- Keys ---")
line(bool(settings.gemini_api_key), "GEMINI_API_KEY set")
line(bool(settings.pixabay_api_key), "PIXABAY_API_KEY set")
try:
    from app.services.api_key import get_status
    st = get_status(force=True)
    line(st.get("state") == "ok", "Gemini key live check", f"{st.get('state')} {st.get('message', '')}"[:90])
except Exception as exc:
    line(False, "Gemini key live check", str(exc)[:90])
print("--- Flags ---")
print(f"  AUTO_PRODUCE={settings.auto_produce} AUTO_PUBLISH={settings.auto_publish} "
      f"privacy={settings.default_privacy} daily_limit={settings.daily_upload_limit}")
line(settings.default_privacy == "private", "Privacy private (audit se pehle)")
print("--- Server ---")
try:
    r = httpx.get(f"http://127.0.0.1:{a.port}/health", timeout=5)
    line(r.status_code == 200, f"API port {a.port}")
    pub = httpx.get(f"http://127.0.0.1:{a.port}/publishing", timeout=5).json()
    print("  publishing:", pub)
except Exception as exc:
    line(False, f"API port {a.port}", "server nahi chal raha")
print("\nResult:", "sab theek" if bad == 0 else f"{bad} masle")
sys.exit(0 if bad == 0 else 1)
