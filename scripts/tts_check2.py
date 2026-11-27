"""TTS jaanch 2: python -m scripts.tts_check2. Kuch badalta nahi."""
import asyncio
import json
import re
import sqlite3
import time
from pathlib import Path

import edge_tts

from app.core.config import BASE_DIR
from app.services.compliance import setting

VOICE = "ur-PK-AsadNeural"


async def speak(text, voice):
    got = 0
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            got += 1
    return got


def texts(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and re.search(r"[\u0600-\u06ff]", v):
                out.append(v)
            else:
                texts(v, out)
    elif isinstance(obj, list):
        for v in obj:
            texts(v, out)


def main():
    db = setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db")
    con = sqlite3.connect(db)
    voice_row = con.execute("SELECT run_dir FROM videos WHERE id = 19").fetchone()
    con.close()
    items = []
    texts(json.loads((Path(voice_row[0]) / "storyboard.json").read_text(encoding="utf-8")), items)
    print(f"{len(items)} Urdu text mile, voice: {VOICE}")
    for pause in (0, 2):
        print(f"--- har request ke beech {pause}s ruk kar ---")
        ok = 0
        for i, t in enumerate(items, 1):
            try:
                asyncio.run(speak(t, VOICE))
                ok += 1
            except Exception as exc:
                print(f"  {i:2d} FAIL: {type(exc).__name__}: {str(exc)[:150]}")
            time.sleep(pause)
        print(f"  natija: {ok}/{len(items)} OK")


if __name__ == "__main__":
    main()