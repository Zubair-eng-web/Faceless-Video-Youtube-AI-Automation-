"""Task 107b: studio background + ASS overlay (label, lower-thirds, ticker, captions) -> 16:9 video.

FFmpeg cwd = run folder hota hai taake Windows path ass filter mein na bigde.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from app.services import news_core as nc

BG_COLOR = "0x10223f"


class RenderError(RuntimeError):
    pass


def _run(run, cmd, cwd):
    r = run(cmd, cwd=str(cwd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RenderError("ffmpeg fail: " + str(r.stderr).strip()[-300:])


def render_news(script, voice, run_dir, run=None, width=1920, height=1080, fps=30, font="Arial"):
    run = run or subprocess.run
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    ass = nc.build_ass(script, width, height, font, tl=voice["timeline"], captions=True)
    (run_dir / "overlay.ass").write_text(ass, encoding="utf-8")
    audio = str(Path(voice["path"]).resolve())
    dur = float(voice["duration"]) + 0.5
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
           "-f", "lavfi", "-i", "color=c=%s:s=%dx%d:r=%d:d=%.2f" % (BG_COLOR, width, height, fps, dur),
           "-i", audio, "-vf", "ass=overlay.ass",
           "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "news_video.mp4"]
    _run(run, cmd, run_dir)
    at = min(1.0, float(voice["duration"]) / 2)
    tcmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-ss", "%.2f" % at, "-i", "news_video.mp4",
            "-frames:v", "1", "-vf", "scale=1280:720", "-q:v", "3", "news_thumb.jpg"]
    _run(run, tcmd, run_dir)
    return run_dir / "news_video.mp4", run_dir / "news_thumb.jpg"