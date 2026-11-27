"""Live test (Task 106): voice library se ek profile banakar asli Edge TTS se preview.
Internet aur ffprobe chahiye. Usage: python -m scripts.try_voice_library [--language English] [--text "..."]"""
import argparse
import sys
from pathlib import Path

from app.services import voice_library as lib

SAMPLES = {
    "English": "AI is changing how we make videos.",
    "Spanish": "Hola, bienvenidos a nuestro canal.",
    "French": "Bonjour, bienvenue sur notre chaine.",
    "Urdu": "\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u06cc\u06a9\u0645\u060c \u062e\u0648\u0634 \u0622\u0645\u062f\u06cc\u062f\u06d4",
    "Hindi": "\u0928\u092e\u0938\u094d\u0924\u0947, \u0906\u092a\u0915\u093e \u0938\u094d\u0935\u093e\u0917\u0924 \u0939\u0948\u0964",
    "Arabic": "\u0645\u0631\u062d\u0628\u0627 \u0628\u0643\u0645 \u0641\u064a \u0642\u0646\u0627\u062a\u0646\u0627.",
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--language", default="English")
    ap.add_argument("--text", default=None)
    args = ap.parse_args(argv)
    language = args.language.strip().title()
    out = Path("output") / "voice_library_try"
    out.mkdir(parents=True, exist_ok=True)
    db = out / "try.db"
    if db.exists():
        db.unlink()
    lib.init_tables(db)
    prof = lib.create_profile(db, "narrator", "Try Narrator", language, rate_pct=-5, description="live test")
    if language == "English":
        lib.add_pronunciation(db, language, "AI", "A I", prof["id"])
    text = args.text or SAMPLES.get(language, "Hello")
    try:
        res = lib.preview_profile(db, prof["id"], text, out)
    except Exception as exc:
        print("FAIL: %s" % exc)
        return 1
    print("OK  voice=%s rate=%s pitch=%s" % (res["voice"], res["rate"], res["pitch"]))
    print("    text (rules ke baad): %s" % res["text"])
    print("    %.2f sec  ->  %s" % (res["duration"], res["path"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())