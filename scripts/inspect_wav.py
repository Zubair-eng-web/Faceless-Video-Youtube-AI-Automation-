"""WAV ka naksha (kuch nahi badalta, sirf <naam>_fixed.wav banata hai). Usage: python -m scripts.inspect_wav <file.wav>"""
import sys
import wave
from pathlib import Path

import numpy as np


def main():
    src = Path(sys.argv[1])
    with wave.open(str(src), "rb") as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    print("Duration %.2fs | sample rate %d" % (len(a) / sr, sr))
    print("\nAwaaz ka zor har 0.5 second (# jitna zyada utna lamba):")
    step = int(0.5 * sr)
    for i in range(0, len(a), step):
        rms = float(np.sqrt(np.mean(a[i:i + step] ** 2)))
        print("  %5.1fs  %-30s %.3f" % (i / sr, "#" * int(rms * 120), rms))
    print("\nAakhri 300 ms, har 30 ms ka peak:")
    seg = int(0.03 * sr)
    tail = a[-10 * seg:]
    print("  " + "  ".join("%.2f" % np.max(np.abs(tail[j * seg:(j + 1) * seg])) for j in range(10)))
    jump = np.max(np.abs(np.diff(a[-int(0.05 * sr):])))
    print("Aakhri 50 ms mein sab se bada achanak uchhal: %.3f (0.3 se zyada = click ka shak)" % jump)
    loud = np.where(np.abs(a) > 0.95)[0]
    print("Peak 0.95 se oopar ke samples: %d (zyada ho to awaaz clip ho rahi hai)" % len(loud))
    from app.services.shayari_sindhi import trim_tail_glitch
    fixed = trim_tail_glitch(a.copy(), sr, scale=1.0)
    print("Kharab ant kata: %.2fs" % ((len(a) - len(fixed)) / sr))
    n = int(0.08 * sr)
    fixed[-n:] *= np.linspace(1.0, 0.0, n, dtype=np.float32)
    fixed = np.concatenate([fixed, np.zeros(int(0.4 * sr), dtype=np.float32)])
    out = src.with_name(src.stem + "_fixed.wav")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(fixed, -1, 1) * 32767).astype("<i2").tobytes())
    print("\nBani:", out, "(ant mein 80ms fade-out + 0.4s khamoshi)")


if __name__ == "__main__":
    main()