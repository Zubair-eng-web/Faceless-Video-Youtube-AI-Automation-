"""Failed Sindhi videos ke cached sher ki lambai (koi Gemini request nahi). Usage: python -m scripts.sindhi_units"""
import json
import re
import sqlite3
from pathlib import Path

from app.core.config import settings
from app.services import tts

con = sqlite3.connect(str(settings.db_path))
rows = con.execute("select id, run_dir from videos where status='failed' and language='Sindhi' "
                   "order by id desc limit 3").fetchall()
for vid, run_dir in rows:
    run = Path(run_dir or "")
    poem = {}
    try:
        poem = json.loads((run / "shayari_poem.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    words = {int(u["index"]): u["word_count"] for u in poem.get("units", [])}
    print("#%s | %s | sher: %d | kul lafz: %d" % (vid, run.name, len(words), sum(words.values())))
    for f in sorted((run / "audio").glob("unit_*.mp3")):
        m = re.match(r"unit_(\d+)_", f.name)
        idx = int(m.group(1)) if m else 0
        sec = tts.audio_duration(f)
        w = max(1, words.get(idx, 1))
        print("   sher %d | %6.1fs | %d lafz | %.1fs per lafz" % (idx, sec, w, sec / w))
    print()