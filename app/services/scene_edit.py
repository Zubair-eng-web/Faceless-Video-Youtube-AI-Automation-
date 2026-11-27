"""Task 110 (hissa 1): scene reorder, duplicate, delete aur clip swap.

Sirf storyboard.json aur clips.json badalta hai (pehle backup). Edit ke baad
voiceover.json hata di jati hai kyunke scenes ki tarteeb/ginti badal gayi;
redo.redo_run use dobara banata hai. Render yahan nahi hota.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from app.core.models import Storyboard
from app.services.pixabay import SceneClip
import json


class SceneEditError(RuntimeError):
    pass


def load_state(run_dir):
    run = Path(run_dir)
    try:
        board = Storyboard.model_validate_json((run / "storyboard.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SceneEditError("storyboard.json nahi mila ya kharab hai") from exc
    try:
        raw = json.loads((run / "clips.json").read_text(encoding="utf-8"))
        clips = [SceneClip.model_validate(c) for c in raw]
    except (OSError, ValueError):
        clips = []
    return board, clips


def backup(run_dir) -> Path:
    run = Path(run_dir)
    base = run / "scene_edit_backups"
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dest, n = base / stamp, 1
    while dest.exists():
        n += 1
        dest = base / ("%s_%d" % (stamp, n))
    dest.mkdir(parents=True)
    for name in ("storyboard.json", "clips.json", "voiceover.json"):
        if (run / name).exists():
            shutil.copy2(run / name, dest / name)
    return dest


def save_state(run_dir, board, clips) -> Path:
    run = Path(run_dir)
    dest = backup(run)
    (run / "storyboard.json").write_text(board.model_dump_json(indent=2), encoding="utf-8")
    (run / "clips.json").write_text("[" + ",".join(c.model_dump_json() for c in clips) + "]", encoding="utf-8")
    (run / "voiceover.json").unlink(missing_ok=True)
    return dest


def _numbers(board) -> list[int]:
    return [s.number for s in board.scenes]


def _need(board, number: int) -> None:
    if number not in _numbers(board):
        raise SceneEditError("Scene %s maujood nahi (scenes: %s)" % (number, _numbers(board)))


def _rebuild(board, clips, order):
    """order: purane scene numbers ki nayi tarteeb (duplicate ho sakte hain)."""
    scenes_by = {s.number: s for s in board.scenes}
    clip_by = {c.scene_number: c for c in clips}
    new_scenes, new_clips = [], []
    for i, old in enumerate(order, 1):
        new_scenes.append(scenes_by[old].model_copy(update={"number": i}))
        if old in clip_by:
            new_clips.append(clip_by[old].model_copy(update={"scene_number": i}))
    return board.model_copy(update={"scenes": new_scenes}), new_clips


def move_scene(run_dir, number: int, position: int):
    board, clips = load_state(run_dir)
    _need(board, number)
    order = [n for n in _numbers(board) if n != number]
    position = max(1, min(int(position), len(order) + 1))
    order.insert(position - 1, number)
    board, clips = _rebuild(board, clips, order)
    save_state(run_dir, board, clips)
    return board


def duplicate_scene(run_dir, number: int):
    board, clips = load_state(run_dir)
    _need(board, number)
    order = []
    for n in _numbers(board):
        order.append(n)
        if n == number:
            order.append(n)
    board, clips = _rebuild(board, clips, order)
    save_state(run_dir, board, clips)
    return board


def delete_scene(run_dir, number: int):
    board, clips = load_state(run_dir)
    _need(board, number)
    if len(board.scenes) <= 1:
        raise SceneEditError("Aakhri scene delete nahi ho sakta")
    board, clips = _rebuild(board, clips, [n for n in _numbers(board) if n != number])
    save_state(run_dir, board, clips)
    return board


def swap_clips(run_dir, a: int, b: int):
    board, clips = load_state(run_dir)
    _need(board, a)
    _need(board, b)
    by = {c.scene_number: c for c in clips}
    if a not in by or b not in by:
        raise SceneEditError("Dono scenes ki clip maujood honi chahiye")
    swapped = []
    for c in clips:
        if c.scene_number == a:
            swapped.append(by[b].model_copy(update={"scene_number": a}))
        elif c.scene_number == b:
            swapped.append(by[a].model_copy(update={"scene_number": b}))
        else:
            swapped.append(c)
    save_state(run_dir, board, swapped)
    return board


def last_voice(run_dir):
    """Backups mein se sab se nayi voiceover.json ki awaaz (edit ke baad awaaz na kho jaye)."""
    base = Path(run_dir) / "scene_edit_backups"
    if not base.is_dir():
        return None
    for d in sorted(base.iterdir(), reverse=True):
        f = d / "voiceover.json"
        if not f.exists():
            continue
        try:
            voice = json.loads(f.read_text(encoding="utf-8")).get("voice")
        except (OSError, ValueError, AttributeError):
            continue
        if voice:
            return voice
    return None


def rerender(run_dir, progress=print, **kwargs):
    """redo_run chalata hai: purani awaaz, run ki settings (transition/volume) aur baqi purani files reuse."""
    from app import pipeline as P
    from app.services.redo import redo_run
    from app.services.scene_render import render_with_settings

    saved = last_voice(run_dir)

    def vo_fn(*args, **kw):
        if not kw.get("voice") and saved:
            kw["voice"] = saved
        return P.generate_voiceover(*args, **kw)

    kwargs.setdefault("voiceover_fn", vo_fn)
    kwargs.setdefault("render_fn", render_with_settings)
    return redo_run(run_dir, edits=(), progress=progress, **kwargs)
