"""Edge TTS mein Sindhi ki awaaz hai ya nahi. Kuch badalta nahi. Usage: python -m scripts.check_sindhi_voice"""
import asyncio

import edge_tts


async def main():
    voices = await edge_tts.list_voices()
    sindhi = [v for v in voices if str(v.get("Locale", "")).lower().startswith("sd")
              or "sindhi" in str(v.get("FriendlyName", "")).lower()]
    print("Kul awaazen:", len(voices))
    if not sindhi:
        print("Sindhi ki koi awaaz NAHI mili. Apni recording use karein (--recording).")
    for v in sindhi:
        print(" -", v["ShortName"], "|", v.get("Gender"), "|", v.get("FriendlyName"))
    print("\nUrdu awaazen (muqabla ke liye):")
    for v in voices:
        if str(v.get("Locale", "")).lower().startswith("ur"):
            print(" -", v["ShortName"], "|", v.get("Gender"))


if __name__ == "__main__":
    asyncio.run(main())