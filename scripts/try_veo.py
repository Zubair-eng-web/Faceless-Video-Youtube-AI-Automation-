"""Live test (PAISE LAGTE HAIN): Veo se ek clip. Usage:
  python -m scripts.try_veo "a glowing black hole in deep space" [--portrait] --yes"""
import argparse
import sys
from pathlib import Path

from app.core.config import settings
from app.services import veo_clip


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--portrait", action="store_true")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    cost = veo_clip.CLIP_SECONDS * float(getattr(settings, "veo_usd_per_second", 0.75))
    model = getattr(settings, "veo_model", "") or veo_clip.DEFAULT_MODEL
    print(f"Model: {model} | andaza kharcha: ${cost:.2f} (VEO_USD_PER_SECOND ke hisab se)")
    if not a.yes:
        sys.exit("Paise lagenge. Chalane ke liye --yes lagayen.")
    out = Path(settings.cache_dir) / "veo_test.mp4"
    veo_clip.generate_video(a.prompt, out, "9:16" if a.portrait else "16:9")
    print("Bani:", out)


if __name__ == "__main__":
    main()
