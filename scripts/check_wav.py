"""WAV ki jaanch (kuch nahi badalta). Usage: python -m scripts.check_wav <file.wav>"""
import sys
import wave

import numpy as np


def main():
    with wave.open(sys.argv[1], "rb") as w:
        sr, n, width = w.getframerate(), w.getnframes(), w.getsampwidth()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    print("Duration: %.2fs | sample rate: %d | width: %d" % (len(a) / sr, sr, width))
    tail = a[-int(0.2 * sr):]
    head = a[: int(0.2 * sr)]
    print("Aakhri 0.2s ka peak: %.3f | shuru ke 0.2s ka peak: %.3f" % (np.max(np.abs(tail)), np.max(np.abs(head))))
    print("Aakhri sample ki value: %.3f" % a[-1])
    last = np.where(np.abs(a) > 0.02)[0]
    if len(last):
        print("Aakhri awaaz (>0.02) %.2fs par, file ke khatam se %.2fs pehle" % (last[-1] / sr, (len(a) - last[-1]) / sr))
    if np.max(np.abs(tail)) > 0.1 or abs(a[-1]) > 0.05:
        print("=> File achanak bachi hui awaaz par khatam hoti hai (shayad kata hua, aakhri 0.2s mein awaaz zor se chal rahi hai).")
    else:
        print("=> File ka ant saaf hai (awaaz dheere khatam hoti hai).")


if __name__ == "__main__":
    main()