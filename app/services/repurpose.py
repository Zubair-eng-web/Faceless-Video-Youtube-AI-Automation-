"""Repurposing Studio: Long video se 9:16 Short clip katna (FFmpeg). Original video nahi badalti."""
import json
import re
from pathlib import Path

from app.services.video_editor import VideoError, probe_video, run_ffmpeg

MIN_SECONDS = 15.0
MAX_SECONDS = 90.0
MODES = ("crop", "blur")
WIDTH, HEIGHT, FPS = 1080, 1920, 30
NAME_RE = re.compile(r"^short_\d{2,3}\.mp4$")


class RepurposeError(ValueError):
    pass


def validate_range(start, end, duration):
    try:
        start, end = float(start), float(end)
    except (TypeError, ValueError):
        raise RepurposeError("Start aur end numbers hone chahiye")
    if start < 0 or end <= start:
        raise RepurposeError("End, start se bada hona chahiye")
    if duration and end > duration + 0.01:
        raise RepurposeError("End video ki lambai (%.1f s) se zyada hai" % duration)
    length = end - start
    if length < MIN_SECONDS:
        raise RepurposeError("Clip kam az kam %d second ki honi chahiye" % MIN_SECONDS)
    if length > MAX_SECONDS:
        raise RepurposeError("Clip zyada se zyada %d second ki ho sakti hai" % MAX_SECONDS)
    return round(start, 2), round(end, 2)


def suggest_windows(duration, length=45.0, count=5):
    """Video mein barabar faasle par `count` windows (ye sirf andaza hai, content ki samajh nahi)."""
    duration = float(duration or 0)
    if duration < MIN_SECONDS:
        return []
    length = min(length, duration, MAX_SECONDS)
    count = max(1, min(count, int(duration // length) or 1))
    out = []
    for i in range(count):
        centre = (i + 0.5) / count * duration
        start = min(max(0.0, centre - length / 2), duration - length)
        out.append({"start": round(start, 1), "end": round(start + length, 1)})
    return out


def build_args(src, start, end, out, mode="blur", crf=21):
    if mode not in MODES:
        raise RepurposeError("mode crop ya blur hona chahiye")
    fit = "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (WIDTH, HEIGHT, WIDTH, HEIGHT)
    tail = "setsar=1,fps=%d,format=yuv420p" % FPS
    if mode == "crop":
        graph = "[0:v]%s,%s[v]" % (fit, tail)
    else:
        graph = ("[0:v]split=2[a][b];[a]%s,boxblur=20:5[bg];[b]scale=%d:-2[fg];"
                 "[bg][fg]overlay=(W-w)/2:(H-h)/2,%s[v]" % (fit, WIDTH, tail))
    return ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-ss", "%.2f" % start, "-i", str(src),
            "-t", "%.2f" % (end - start), "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", str(out)]


def list_clips(out_dir):
    d = Path(out_dir)
    if not d.is_dir():
        return []
    clips = []
    for f in sorted(d.glob("short_*.mp4")):
        if not NAME_RE.match(f.name):
            continue
        meta = {}
        try:
            meta = json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        clips.append({"name": f.name, "size_mb": round(f.stat().st_size / 1048576, 2), **meta})
    return clips


def _next_name(out_dir):
    nums = [int(f.stem.split("_")[1]) for f in Path(out_dir).glob("short_*.mp4") if NAME_RE.match(f.name)]
    return "short_%02d.mp4" % (max(nums, default=0) + 1)


def cut_short(src, out_dir, start, end, mode="blur", runner=run_ffmpeg, probe=probe_video):
    src = Path(src)
    if not src.is_file():
        raise RepurposeError("Source video file nahi mili")
    info = probe(src)
    start, end = validate_range(start, end, info.get("duration"))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = _next_name(out_dir)
    target = out_dir / name
    runner(build_args(src, start, end, target, mode))
    if not target.exists() or target.stat().st_size == 0:
        raise VideoError("Short clip nahi bani")
    meta = {"start": start, "end": end, "mode": mode, "source": src.name}
    target.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
    return {"name": name, "size_mb": round(target.stat().st_size / 1048576, 2), **meta}