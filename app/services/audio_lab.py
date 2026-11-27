"""Voice & Audio Lab: audio validation, music balance, subtitle sync, loudness consistency.
Sirf FFmpeg/FFprobe; kuch nahi badalta, result run folder ki audio_lab.json mein."""
import json
import math
import re
import statistics
import subprocess
from datetime import datetime
from pathlib import Path

from app.services import quality as q
from app.services.qa_score import grade

AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
MAX_VOL_RE = re.compile(r"max_volume:\s*(-?[\d.]+|-inf)\s*dB")
MAX_SCENE_FILES = 40
QUIET_DB, LOUD_DB, CLIP_DB = -30.0, -10.0, -0.1
BALANCE_MIN_DB, BALANCE_MAX_DB = 8.0, 30.0
CONSISTENCY_RANGE_DB = 6.0


def _run(cmd, timeout=180):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def probe_audio(path) -> dict:
    r = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
              "-of", "json", str(path)], 30)
    if r.returncode != 0:
        raise ValueError("ffprobe fail: " + (r.stderr or "")[-200:])
    data = json.loads(r.stdout or "{}")
    streams = data.get("streams", [])
    return {"duration": float((data.get("format") or {}).get("duration") or 0),
            "has_audio": any(s.get("codec_type") == "audio" for s in streams)}


def measure_log(path) -> str:
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(path), "-vn",
              "-af", "silencedetect=noise=-40dB:d=1.5,volumedetect", "-f", "null", "-"])
    if r.returncode != 0:
        raise ValueError("ffmpeg fail: " + (r.stderr or "")[-200:])
    return r.stderr


def _num(x):
    return None if x is None or math.isinf(x) else round(x, 1)


def score(issues) -> int:
    return max(0, 100 - sum(15 if i["level"] == "error" else 4 for i in issues))


def evaluate(info: dict, log: str):
    """(issues, stats). Pure function, tests ke liye."""
    issues, stats = [], {"duration": round(info.get("duration", 0), 2)}

    def add(level, code, msg):
        issues.append({"level": level, "code": code, "message": msg})

    if not info.get("has_audio") or info.get("duration", 0) <= 0:
        add("error", "corrupted", "Audio stream nahi mili ya file kharab hai")
        return issues, stats
    mean = q.parse_mean_volume(log)
    m = MAX_VOL_RE.search(log)
    peak = float(m.group(1)) if m else None
    stats["mean_db"], stats["peak_db"] = _num(mean), _num(peak)
    if mean is not None and math.isinf(mean):
        add("error", "silent", "Audio bilkul khamosh hai")
    elif mean is not None and mean < QUIET_DB:
        add("warning", "too_quiet", f"Awaaz bohat halki hai ({mean:.1f} dB)")
    elif mean is not None and mean > LOUD_DB:
        add("warning", "too_loud", f"Awaaz bohat tez hai ({mean:.1f} dB)")
    if peak is not None and not math.isinf(peak) and peak >= CLIP_DB:
        add("warning", "clipping", f"Clipping ka khatra (peak {peak:.1f} dB)")
    for start, dur in q.parse_silences(log, info["duration"]):
        if start < 0.05:
            add("warning", "leading_silence", f"Shuru mein {dur:.1f}s ki khamoshi")
        else:
            add("warning", "long_silence", f"{dur:.1f}s ki khamoshi {start:.1f}s par")
    return issues, stats


def analyze_audio(path, probe=probe_audio, measure=measure_log) -> dict:
    try:
        info = probe(path)
        log = measure(path) if info.get("has_audio") else ""
    except Exception as exc:  # noqa: BLE001
        issues = [{"level": "error", "code": "corrupted", "message": "Audio parhi nahi ja saki: " + str(exc)[:150]}]
        return {"issues": issues, "stats": {}, "score": score(issues), "grade": grade(score(issues))}
    issues, stats = evaluate(info, log)
    s = score(issues)
    return {"issues": issues, "stats": stats, "score": s, "grade": grade(s)}


def balance(voice_mean, music_mean) -> dict:
    if voice_mean is None or music_mean is None:
        return {"available": False, "reason": "Voice ya music ki alag file nahi mili"}
    diff = round(voice_mean - music_mean, 1)
    status = "music_too_loud" if diff < BALANCE_MIN_DB else "music_too_quiet" if diff > BALANCE_MAX_DB else "ok"
    return {"available": True, "voice_db": voice_mean, "music_db": music_mean, "difference_db": diff,
            "status": status, "note": "Source files ka farq; final mix ki ducking nahi naapi gayi"}


def consistency(scene_means: dict) -> dict:
    vals = [v for v in scene_means.values() if v is not None]
    if len(vals) < 2:
        return {"available": False, "reason": "Kam az kam 2 scene audio files chahiye"}
    rng = round(max(vals) - min(vals), 1)
    return {"available": True, "scenes": len(vals), "range_db": rng, "stdev_db": round(statistics.pstdev(vals), 1),
            "ok": rng <= CONSISTENCY_RANGE_DB, "note": "Loudness ki consistency; asal awaaz ki pehchan nahi"}


def sync_check(ass_text: str, duration: float) -> list:
    issues = []
    lines = q.parse_ass_dialogues(ass_text)
    if not lines:
        return [{"level": "error", "code": "no_captions", "message": "Captions mein koi line nahi"}]
    lines.sort()
    if lines[0][0] > 3.0:
        issues.append({"level": "warning", "code": "late_first_caption",
                       "message": f"Pehla caption {lines[0][0]:.1f}s par aata hai"})
    if duration and max(e for _, e in lines) > duration + 0.5:
        issues.append({"level": "error", "code": "caption_overrun", "message": "Captions video ke baad tak chal rahe hain"})
    for (s1, e1), (s2, _) in zip(lines, lines[1:]):
        if s2 - e1 > 2.0:
            issues.append({"level": "warning", "code": "caption_gap", "message": f"{s2 - e1:.1f}s ka gap {e1:.1f}s par"})
    return issues[:20]


def _first(folder: Path, patterns):
    for pat in patterns:
        found = sorted(folder.glob(pat))
        if found:
            return found[0]
    return None


def find_tracks(run_dir: Path) -> dict:
    return {
        "voice": _first(run_dir, ["audio/voiceover.*", "voiceover.*", "audio/narration.*", "narration.*"]),
        "music": _first(run_dir, ["music/*.wav", "music/*.mp3", "music_gen/*.wav", "music_gen/*.mp3", "music.*"]),
        "scenes": sorted((run_dir / "audio").glob("scene_*.mp3"))[:MAX_SCENE_FILES] if (run_dir / "audio").is_dir() else [],
        "final": (run_dir / "video.mp4") if (run_dir / "video.mp4").exists() else None,
    }


def run_lab(run_dir, analyze=analyze_audio, save=True) -> dict:
    rd = Path(run_dir)
    t = find_tracks(rd)
    out = {"available": True, "generated_at": datetime.now().isoformat(timespec="seconds"),
           "files": {"voice": bool(t["voice"]), "music": bool(t["music"]), "scene_files": len(t["scenes"]),
                     "final_video": bool(t["final"])}, "issues": []}
    if not (t["final"] or t["voice"] or t["scenes"]):
        return {"available": False, "reason": "Is run folder mein koi audio ya video file nahi mili"}
    means = {}
    if t["final"]:
        r = analyze(t["final"])
        out["final_mix"] = r
        out["issues"] += [dict(i, source="final_mix") for i in r["issues"]]
        out["score"], out["grade"] = r["score"], r["grade"]
        cap = rd / "captions.ass"
        if cap.exists():
            dur = r["stats"].get("duration") or 0
            sy = sync_check(cap.read_text(encoding="utf-8-sig"), dur)
            out["sync"] = {"issues": sy}
            out["issues"] += [dict(i, source="captions") for i in sy]
    vm = mm = None
    if t["voice"]:
        vm = analyze(t["voice"])["stats"].get("mean_db")
    if t["music"]:
        mm = analyze(t["music"])["stats"].get("mean_db")
    out["balance"] = balance(vm, mm)
    if out["balance"].get("available") and out["balance"]["status"] != "ok":
        out["issues"].append({"level": "warning", "code": out["balance"]["status"], "source": "balance",
                              "message": f"Voice/music farq {out['balance']['difference_db']} dB"})
    for p in t["scenes"]:
        means[p.name] = analyze(p)["stats"].get("mean_db")
    out["consistency"] = dict(consistency(means), per_scene=means)
    if out["consistency"].get("available") and not out["consistency"]["ok"]:
        out["issues"].append({"level": "warning", "code": "inconsistent_loudness", "source": "scenes",
                              "message": f"Scenes ki loudness mein {out['consistency']['range_db']} dB ka farq"})
    if "score" not in out:
        out["score"] = score(out["issues"])
        out["grade"] = grade(out["score"])
    if save:
        (rd / "audio_lab.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def load_saved(run_dir):
    f = Path(run_dir) / "audio_lab.json"
    try:
        return json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else None
    except (OSError, ValueError):
        return None