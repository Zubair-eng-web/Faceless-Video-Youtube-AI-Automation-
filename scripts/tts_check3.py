"""TTS jaanch 3: python -m scripts.tts_check3. Asli edge_synthesize se. Kuch badalta nahi."""
import asyncio
import tempfile
import time
from pathlib import Path

from app.services import tts

TEXTS = [
    "تیز دھوپ اور شدید گرمی نے اس کا جینا محال کر دیا تھا۔",
    "نہ کھانے کو کچھ تھا اور نہ ہی پینے کو پانی کا ایک قطرہ۔",
    "اس نے اپنی ہمت نہیں ہاری اور چلنا جاری رکھا۔",
    "دن کی تپش کے بعد رات کی سردی نے بھی اسے بہت ستایا۔",
    "سات دن گزرنے کے بعد بالآخر اسے مدد مل گئی۔",
    "یہ زندگی کی ایک ناقابل یقین بقا کی کہانی ہے۔",
]


def main():
    voice = tts.pick_voice("Urdu")
    print("voice:", voice)
    tmp = Path(tempfile.mkdtemp())
    for pause in (0, 2):
        print(f"--- har request ke beech {pause}s ---")
        ok = 0
        for i, t in enumerate(TEXTS, 1):
            try:
                words = asyncio.run(tts.edge_synthesize(t, voice, "+0%", tmp / f"s{pause}_{i}.mp3"))
                ok += 1
                print(f"  {i} OK ({len(words)} word timings)")
            except Exception as exc:
                print(f"  {i} FAIL: {type(exc).__name__}: {str(exc)[:200]}")
            time.sleep(pause)
        print(f"  natija: {ok}/{len(TEXTS)}")


if __name__ == "__main__":
    main()