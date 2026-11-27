"""Task 110: scene edit. Render sirf `render` command par.

Run folder ki copy par try karein:
  python -m scripts.scene_edit <run> show
  python -m scripts.scene_edit <run> move 5 2           (scene 5 ko position 2 par)
  python -m scripts.scene_edit <run> dup 3
  python -m scripts.scene_edit <run> delete 4
  python -m scripts.scene_edit <run> swap 2 6           (do scenes ki clips badalna)
  python -m scripts.scene_edit <run> replace 4 file.mp4 --license "own work" --owner-confirmed [--author NAME]
  python -m scripts.scene_edit <run> set [--transition 0.5] [--type dissolve] [--music-volume 0.1]
                                         [--reset-music-volume] [--duck | --no-duck] [--sfx | --no-sfx]
  python -m scripts.scene_edit <run> settings
  python -m scripts.scene_edit <run> render             (voiceover dobara + final video)
"""
from __future__ import annotations

import argparse

from app.services import scene_edit as se
from app.services import scene_render as sr


def show(run):
    board, clips = se.load_state(run)
    by = {c.scene_number: c for c in clips}
    for s in board.scenes:
        c = by.get(s.number)
        print("%2d | %-28s | clip: %s | %s" % (
            s.number, (s.search_query or "")[:28], (c.clip_id if c else "-"), (s.narration or "")[:50]))


def build_parser():
    ap = argparse.ArgumentParser(description="Scene edit")
    ap.add_argument("run")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    p = sub.add_parser("move")
    p.add_argument("number", type=int)
    p.add_argument("position", type=int)
    sub.add_parser("dup").add_argument("number", type=int)
    sub.add_parser("delete").add_argument("number", type=int)
    p = sub.add_parser("swap")
    p.add_argument("a", type=int)
    p.add_argument("b", type=int)
    p = sub.add_parser("replace")
    p.add_argument("number", type=int)
    p.add_argument("file")
    p.add_argument("--license", required=True)
    p.add_argument("--author", default="")
    p.add_argument("--owner-confirmed", action="store_true")
    p = sub.add_parser("set")
    p.add_argument("--transition", type=float)
    p.add_argument("--type", choices=sr.TRANSITION_TYPES)
    p.add_argument("--music-volume", type=float)
    p.add_argument("--reset-music-volume", action="store_true")
    p.add_argument("--duck", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--sfx", action=argparse.BooleanOptionalAction, default=None)
    sub.add_parser("settings")
    sub.add_parser("render")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.cmd == "move":
            se.move_scene(a.run, a.number, a.position)
        elif a.cmd == "dup":
            se.duplicate_scene(a.run, a.number)
        elif a.cmd == "delete":
            se.delete_scene(a.run, a.number)
        elif a.cmd == "swap":
            se.swap_clips(a.run, a.a, a.b)
        elif a.cmd == "replace":
            info = sr.replace_clip(a.run, a.number, a.file, a.license, a.owner_confirmed, a.author)
            print("Scene %d ki clip badal gayi: %s" % (a.number, info["clip"].path))
            if info["warning"]:
                print("Dhyan:", info["warning"])
            return 0
        elif a.cmd == "set":
            changes = {}
            if a.transition is not None:
                changes["transition"] = a.transition
            if a.type:
                changes["transition_type"] = a.type
            if a.reset_music_volume:
                changes["music_volume"] = None
            elif a.music_volume is not None:
                changes["music_volume"] = a.music_volume
            if a.duck is not None:
                changes["duck"] = a.duck
            if a.sfx is not None:
                changes["sfx"] = a.sfx
            if not changes:
                print("Koi setting nahi di.")
                return 2
            sr.update_settings(a.run, **changes)
            print("Settings save ho gayin (render par lagengi).")
            return 0
        elif a.cmd == "settings":
            for k, v in sr.load_settings(a.run).items():
                print("  %s = %s" % (k, v))
            return 0
        elif a.cmd == "render":
            res = se.rerender(a.run)
            print("Render ho gaya: %s (status: %s)" % (getattr(res, "video_path", res), getattr(res, "status", "?")))
            return 0
        show(a.run)
    except se.SceneEditError as exc:
        print("Error:", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())