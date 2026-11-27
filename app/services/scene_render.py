"""Task 110 (hissa 2): clip replace (video/image), transition/volume settings aur settings ke saath render.

Scene ki duration voiceover se aati hai, is liye yahan manual duration nahi hai
(badalne se awaaz aur captions ka sync toot jata). Duration badalne ke liye
narration ka text badlein.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from app.services import scene_edit as se
from app.services import video_editor as ve
from app.services.pixabay import SceneClip

SETTINGS_FILE = "scene_edit_settings.json"
DEFAULTS = {"transition": 0.3, "transition_type": "auto", "music_volume": None, "duck": True, "sfx": True}
TRANSITION_TYPES = ("auto", "fade", "dissolve", "fadeblack", "slideleft", "slideright", "wipeleft")
MIN_TRANSITION = 0.1
MAX_TRANSITION = 1.0
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_CLIP_SECONDS = 20


def _number(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise se.SceneEditError("%s number hona chahiye" % name)
    if not (low <= value <= high):
        raise se.SceneEditError("%s %s se %s ke beech ho" % (name, low, high))
    return float(value)


def _clean(changes: dict) -> dict:
    out = {}
    for key, value in changes.items():
        if key not in DEFAULTS:
            raise se.SceneEditError("Unknown setting: %s" % key)
        if key == "transition":
            out[key] = _number(value, MIN_TRANSITION, MAX_TRANSITION, "transition")
        elif key == "transition_type":
            if value not in TRANSITION_TYPES:
                raise se.SceneEditError("transition_type in mein se ho: " + ", ".join(TRANSITION_TYPES))
            out[key] = value
        elif key == "music_volume":
            out[key] = None if value is None else _number(value, 0.0, 1.0, "music_volume")
        else:
            if not isinstance(value, bool):
                raise se.SceneEditError("%s true ya false ho" % key)
            out[key] = value
    return out


def load_settings(run_dir) -> dict:
    cfg = dict(DEFAULTS)
    try:
        raw = json.loads((Path(run_dir) / SETTINGS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    if isinstance(raw, dict):
        for key in DEFAULTS:
            if key in raw:
                try:
                    cfg.update(_clean({key: raw[key]}))
                except se.SceneEditError:
                    pass
    return cfg


def update_settings(run_dir, **changes) -> dict:
    clean = _clean(changes)
    if not Path(run_dir).is_dir():
        raise se.SceneEditError("Run folder nahi mila")
    cfg = load_settings(run_dir)
    cfg.update(clean)
    (Path(run_dir) / SETTINGS_FILE).write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


def render_with_settings(board, clips, voiceover, out_dir, render_impl=None, **kwargs):
    """redo_run ka render_fn: run folder ki settings lagakar video_editor.render_video chalata hai."""
    impl = render_impl or ve.render_video
    cfg = load_settings(out_dir)
    kw = dict(kwargs)
    kw["transition"] = cfg["transition"]
    kw["duck"] = cfg["duck"]
    kw["sfx"] = cfg["sfx"]
    if cfg["music_volume"] is not None:
        kw["music_volume"] = cfg["music_volume"]
    ttype = cfg["transition_type"]
    if ttype == "auto":
        return impl(board, clips, voiceover, out_dir, **kw)

    original = ve.build_filter_complex

    def patched(*args, **kwds):
        kwds["transitions"] = (ttype,)
        return original(*args, **kwds)

    ve.build_filter_complex = patched  # ek waqt mein ek hi AI/render kaam chalta hai (job lock)
    try:
        return impl(board, clips, voiceover, out_dir, **kw)
    finally:
        ve.build_filter_complex = original


def _target_size(run, probe_fn):
    video = run / "video.mp4"
    if video.exists():
        try:
            info = probe_fn(video)
            return int(info["width"]), int(info["height"])
        except Exception:  # noqa: BLE001 - settings se kaam chala lo
            pass
    return int(ve.settings.video_width), int(ve.settings.video_height)


def _write_clips(run, clips) -> None:
    (Path(run) / "clips.json").write_text("[" + ",".join(c.model_dump_json() for c in clips) + "]",
                                          encoding="utf-8")


def replace_clip(run_dir, number: int, source_file, license_text, owner_confirmed=False, author="",
                 runner=None, probe_fn=None) -> dict:
    """Scene ki clip apni video ya image se badalna. voiceover.json nahi hatti (text wahi hai)."""
    runner = runner or ve.run_ffmpeg
    probe_fn = probe_fn or ve.probe_video
    license_text = " ".join(str(license_text or "").split())
    if not license_text:
        raise se.SceneEditError("License likhna zaroori hai (jaise: own work, CC0)")
    if owner_confirmed is not True:
        raise se.SceneEditError("Tasdeeq zaroori hai ke file apni hai ya likhi ijazat hai")
    src = Path(source_file)
    if not src.is_file():
        raise se.SceneEditError("File nahi mili: %s" % src)
    ext = src.suffix.lower()
    if ext not in VIDEO_EXT | IMAGE_EXT:
        raise se.SceneEditError("File ki qism support nahi: %s" % ext)

    run = Path(run_dir)
    board, clips = se.load_state(run)
    se._need(board, number)
    assets = run / "custom_assets"
    assets.mkdir(exist_ok=True)
    stamp = int(time.time())
    if ext in IMAGE_EXT:
        dest = assets / ("scene_%02d_%d.mp4" % (number, stamp))
        w, h = _target_size(run, probe_fn)
        runner(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-loop", "1", "-i", str(src.resolve()),
                "-t", str(IMAGE_CLIP_SECONDS),
                "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,format=yuv420p" % (w, h, w, h),
                "-r", str(int(ve.settings.video_fps)), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "23", "-an", str(dest.resolve())])
    else:
        dest = assets / ("scene_%02d_%d%s" % (number, stamp, ext))
        shutil.copy2(src, dest)
    if not dest.exists() or dest.stat().st_size == 0:
        raise se.SceneEditError("Clip nahi bani")
    try:
        info = probe_fn(dest)
        width, height, duration = int(info["width"]), int(info["height"]), float(info["duration"])
    except Exception as exc:  # noqa: BLE001
        raise se.SceneEditError("Clip padhi nahi ja saki: %s" % exc) from exc

    new = SceneClip(scene_number=number, clip_id=-stamp, path=str(dest.resolve()), query="custom file",
                    width=width, height=height, duration=duration, portrait=height > width,
                    page_url="", author=str(author or ""), provider="Custom", license=license_text)
    others = [c for c in clips if c.scene_number != number]
    se.backup(run)
    _write_clips(run, sorted(others + [new], key=lambda c: c.scene_number))
    scene = next(s for s in board.scenes if s.number == number)
    warning = None
    if duration < scene.duration + 1.0:
        warning = "Clip (%.1fs) scene ke andaze (%.1fs) se chhoti ho sakti hai" % (duration, scene.duration)
    return {"clip": new, "warning": warning}