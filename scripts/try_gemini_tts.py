"""Gemini TTS test (AI Studio key). Text UTF-8 file se. Usage:
python -m scripts.try_gemini_tts samples\sindhi_test.txt [--voice Kore] [--model NAAM] [--list]"""
import argparse
import os
import wave
from pathlib import Path

from google import genai
from google.genai import types

from app.core.config import settings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--voice", default="Kore")
    ap.add_argument("--model", default="gemini-2.5-flash-preview-tts")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    client = genai.Client(api_key=settings.gemini_api_key)
    if a.list:
        names = [m.name for m in client.models.list() if "tts" in m.name.lower()]
        print("TTS models:", names or "koi nahi mila")
        return
    text = Path(a.file).read_text(encoding="utf-8").strip()
    if len(text) < 5:
        print("File khali hai ya bohat chhoti. Notepad mein Sindhi text paste karke Save karein (UTF-8).")
        return
    print("Text (pehle 40 harf):", text[:40], "| harf:", len(text), "| '?' ki ginti:", text.count("?"))
    if text.count("?") > len(text) // 3:
        print("Text kharab hai ('?' bohat). File ko Notepad mein UTF-8 save karein.")
        return
    prompt = ("Say the following Sindhi poetry slowly, softly and expressively, like a poet reciting at a "
              "mushaira. Pronounce the Sindhi letters as Sindhi:\n\n" + text)
    try:
        resp = client.models.generate_content(
            model=a.model, contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=a.voice)))))
    except Exception as exc:  # noqa: BLE001
        print("API ERROR:", str(exc)[:400])
        return
    cand = (resp.candidates or [None])[0]
    print("finish_reason:", getattr(cand, "finish_reason", None), "| prompt_feedback:", getattr(resp, "prompt_feedback", None))
    parts = getattr(getattr(cand, "content", None), "parts", None) or []
    audio = next((p.inline_data.data for p in parts if getattr(p, "inline_data", None)), None)
    if audio is None:
        print("Audio nahi aayi. Text jawab:", [getattr(p, "text", None) for p in parts])
        return
    os.makedirs("output/gemini_tts", exist_ok=True)
    tag = a.model.replace("models/", "").replace("gemini-", "")
    path = "output/gemini_tts/%s_%s.wav" % (tag, a.voice)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(audio)
    print("Bani:", path)
    os.startfile(os.path.abspath(path))


if __name__ == "__main__":
    main()