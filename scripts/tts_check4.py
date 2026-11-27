"""TTS jaanch 4: python -m scripts.tts_check4. Kuch badalta nahi."""
import asyncio
import re
import tempfile
import unicodedata
from pathlib import Path

from app.services import tts

TEXTS = [
    "نہ کھانے کو کچھ تھا اور نہ ہی پینے کو پانی کا ایک قطرہ۔",
    "اس نے اپنی ہمت نہیں ہاری اور چلنا جاری رکھا۔",
]
HIDDEN = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")


def clean(t):
    return re.sub(r"\s+", " ", HIDDEN.sub(" ", t)).strip()


def main():
    voice = tts.pick_voice("Urdu")
    tmp = Path(tempfile.mkdtemp())
    for t in TEXTS:
        odd = [(hex(ord(c)), unicodedata.name(c, "?")) for c in t if HIDDEN.match(c)]
        print("chhupe characters:", odd or "koi nahi")
        for label, text in (("asli", t), ("saaf", clean(t))):
            ok = 0
            for k in range(3):
                try:
                    asyncio.run(tts.edge_synthesize(text, voice, "+0%", tmp / "x.mp3"))
                    ok += 1
                except Exception:
                    pass
            print(f"  {label}: {ok}/3 OK")


if __name__ == "__main__":
    main()