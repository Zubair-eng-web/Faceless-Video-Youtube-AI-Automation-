"""Usage: python -m scripts.check_shayari_grounded output\runs\<folder>   (1 Gemini request)"""
import sys

from app.services import shayari_grounded as g


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m scripts.check_shayari_grounded <run folder>")
        return
    r = g.check_grounded(sys.argv[1])
    print("Checked :", r["checked"], "| verdict:", r["verdict"], "| bharosa:", r["confidence"])
    if r["matched_work"] or r["matched_author"]:
        print("Match   :", r["matched_work"], "-", r["matched_author"])
    print("Wajah   :", r["explanation"] or r["error"])
    for s in r["sources"]:
        print("  source:", s)


if __name__ == "__main__":
    main()