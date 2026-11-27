"""Live test: Gemini se ek AI image + Ken Burns clip. 1 Gemini image request lagti hai.
Usage: python -m scripts.try_ai_image "a glowing black hole in deep space" """
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from app.services import ai_image


def main() -> int:
    prompt = " ".join(sys.argv[1:]) or "a glowing black hole bending light in deep space"
    out = Path("output/try_ai")
    out.mkdir(parents=True, exist_ok=True)
    scene = SimpleNamespace(number=1, duration=5.0, search_query=prompt, visual_description=prompt)
    clip = ai_image.make_scene_clip_fn(out, max_images=1)(scene, SimpleNamespace(title="Test"))
    if clip is None:
        print("AI image nahi bani. Upar ka error dekhein (free quota / model access ho sakta hai).")
        return 1
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                          "default=noprint_wrappers=1:nokey=1", clip.path], capture_output=True, text=True).stdout.strip()
    print("OK clip:", clip.path, f"| {clip.width}x{clip.height} | {dur}s | provider={clip.provider}")
    print("Browser ya Windows player se dekh lein.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
