"""Lafz ki awaaz sunna aur theek spelling dictionary mein jodna.
Sunna : python -m scripts.pronounce_test "ٹھنڈی ہوا" "ٹھنڈِی ہَوا" [--voice ur-PK-UzmaNeural] [--rate -5]
Jodna : python -m scripts.pronounce_test --add "اصل لفظ=آواز کے لیے سپیلنگ"
"""
import argparse
import asyncio
import os
from pathlib import Path

import edge_tts

from app.services import shayari_pronounce as pron


async def say(text, voice, rate, path):
    await edge_tts.Communicate(text, voice, rate="%+d%%" % rate).save(str(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("texts", nargs="*")
    ap.add_argument("--voice", default="ur-PK-UzmaNeural")
    ap.add_argument("--rate", type=int, default=0)
    ap.add_argument("--add")
    a = ap.parse_args()
    if a.add:
        word, _, spelling = a.add.partition("=")
        if not word.strip() or not spelling.strip():
            raise SystemExit('Format: --add "lafz=spelling"')
        pron.add_rule(word, spelling)
        print("Dictionary mein jora:", word.strip(), "->", spelling.strip())
        return
    out = Path("output/pronounce")
    out.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(a.texts, 1):
        f = out / ("test_%d.mp3" % i)
        asyncio.run(say(t, a.voice, a.rate, f))
        print(i, t, "->", f)
        os.startfile(str(f.resolve()))


if __name__ == "__main__":
    main()