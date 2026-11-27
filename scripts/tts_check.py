"""TTS jaanch: python -m scripts.tts_check. Kuch badalta nahi."""
import asyncio
import json
import sqlite3
from importlib.metadata import version
from pathlib import Path

import edge_tts

from app.core.config import BASE_DIR
from app.services.compliance import setting

VOICE = "en-US-AndrewNeural"


async def speak(text):
    got = 0
    async for chunk in edge_tts.Communicate(text, VOICE).stream():
        if chunk["type"] == "audio":
            got += 1
    return got


def texts(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and any(w in str(k).lower() for w in ("narr", "voice", "text", "script")):
                out.append(v)
            else:
                texts(v, out)
    elif isinstance(obj, list):
        for v in obj:
            texts(v, out)


def main():
    print("edge-tts version:", version("edge-tts"))
    try:
        print("Test 1 (chhota jumla):", asyncio.run(speak("Hello, this is a test.")), "audio chunks")
    except Exception as exc:
        print("Test 1 FAIL:", exc)
        print("=> Masla edge-tts ya internet ka hai, script ka nahi.")
        return
    db = setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db")
    con = sqlite3.connect(db)
    row = con.execute("SELECT run_dir FROM videos WHERE id = 19").fetchone()
    con.close()
    f = Path(row[0]) / "storyboard.json"
    items = []
    texts(json.loads(f.read_text(encoding="utf-8")), items)
    print(f"Video #19: {len(items)} text mile")
    for i, t in enumerate(items, 1):
        try:
            n = asyncio.run(speak(t))
            print(f"  {i:2d} OK   ({n} chunks) {t[:60]!r}")
        except Exception as exc:
            print(f"  {i:2d} FAIL {t[:120]!r} | repr: {t!r}"[:300])


if __name__ == "__main__":
    main()