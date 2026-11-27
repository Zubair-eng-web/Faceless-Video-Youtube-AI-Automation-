"""Tests ke liye nakli TTS / FFmpeg (asli network ya ffmpeg nahi)."""
from pathlib import Path
from types import SimpleNamespace as NS

from app.services import news_core as nc
from app.services.tts import WordTiming


async def fake_synth(text, voice, rate, path):
    Path(path).write_bytes(b"x")
    return [WordTiming(text=w, start=i * 0.3, end=i * 0.3 + 0.25) for i, w in enumerate(text.split())]


def fake_run(cmd, cwd=None, capture_output=True, text=True):
    Path(cwd, cmd[-1]).write_bytes(b"v")
    return NS(returncode=0, stderr="")


def deps(line_seconds=2.0, lines=4):
    return {"synth": fake_synth, "duration_fn": lambda p: line_seconds,
            "concat_fn": lambda paths, out: Path(out).write_bytes(b"a"),
            "trim_fn": lambda *a: None, "run": fake_run, "sleep": lambda s: None,
            "probe": lambda p: line_seconds * lines}


def make_script(mode="fictional"):
    return nc.NewsScript(
        title="Kalpanik Khabarnama", format="talk_show", mode=mode, language="English",
        speakers=[nc.Speaker("h", "Aria Vale", "host", "Host"), nc.Speaker("g", "Dr Imaginary", "guest", "Guest")],
        lines=[nc.Line("h", "Welcome to the show tonight.", ["s1"] if mode == "factual" else [], mode == "factual"),
               nc.Line("g", "Thanks for having me here today."),
               nc.Line("g", "Let us talk about invented science."),
               nc.Line("h", "Great, go on.")],
        sources=[nc.Source("s1", "Report", "https://e.com")] if mode == "factual" else [],
        ticker=["Headline one", "Headline two"])