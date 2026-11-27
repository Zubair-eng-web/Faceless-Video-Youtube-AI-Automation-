"""TTS retry test: python -m scripts.tts_check5. Asli _synth_with_retry se. Kuch badalta nahi."""
import tempfile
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
    tmp = Path(tempfile.mkdtemp())
    for round_no in (1, 2):
        ok = 0
        for i, t in enumerate(TEXTS, 1):
            calls = []

            async def synth(text, v, rate, path, _c=calls):
                _c.append(v)
                return await tts.edge_synthesize(text, v, rate, path)

            try:
                tts._synth_with_retry(synth, t, voice, "+0%", tmp / f"r{round_no}_{i}.mp3", 6, lambda s: None)
                ok += 1
                print(f"  round {round_no} jumla {i}: OK, {len(calls)} koshish, voice={calls[-1]}")
            except Exception as exc:
                print(f"  round {round_no} jumla {i}: FAIL {len(calls)} koshish baad: {str(exc)[:100]}")
        print(f"round {round_no}: {ok}/{len(TEXTS)}")


if __name__ == "__main__":
    main()