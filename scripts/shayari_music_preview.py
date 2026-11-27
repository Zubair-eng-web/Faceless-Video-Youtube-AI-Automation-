"""Shayari music preview: python -m scripts.shayari_music_preview [emotion] [seconds]. Sirf output/shayari_preview mein WAV banata hai."""
import sys
from pathlib import Path

from app.core.config import settings
from app.services import shayari_emotion as emo
from app.services import shayari_music as music


def main(argv) -> int:
    wanted = argv[1] if len(argv) > 1 else None
    secs = float(argv[2]) if len(argv) > 2 else 15.0
    emotions = [wanted] if wanted else list(emo.EMOTIONS)
    out = Path(settings.output_dir) / "shayari_preview"
    out.mkdir(parents=True, exist_ok=True)
    for e in emotions:
        if e not in emo.EMOTIONS:
            print("Emotion galat:", e, "| maujood:", ", ".join(emo.EMOTIONS))
            continue
        seed = music.derive_seed("preview", e, "")
        comp = music.compose(e, 5, secs, seed)
        audio = music.synthesize(comp, secs, seed)
        path = music.write_wav(out / (e + ".wav"), audio)
        print("%-14s %s %3d bpm -> %s" % (e, music.NOTE_NAMES[comp["root_pc"]] + " " + comp["mode"], comp["bpm"], path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
