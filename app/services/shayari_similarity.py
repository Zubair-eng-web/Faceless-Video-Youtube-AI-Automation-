"""Similarity checks (Task 93): text, thumbnail (perceptual hash), clips aur music apni purani videos ke khilaf.
Ye monetization ki guarantee nahi. Audio fingerprint aur Gemini grounded check abhi baqi hain."""
import re
from pathlib import Path

from app.core.config import settings
from app.services import compliance
from app.services import shayari_core as core
from app.services import shayari_scenes as scenes_mod

REPORT_FILE = "shayari_similarity.json"
TEXT_SHINGLE = 3
TEXT_WARN = 0.30
TEXT_BLOCK = 0.60
HASH_NEAR = 6
CLIP_WARN = 0.5


def _shingles(text, n=TEXT_SHINGLE) -> set:
    words = re.findall(r"\w+", (text or "").lower())
    if len(words) < n:
        return set()
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def text_similarity(a, b) -> float:
    sa, sb = _shingles(a), _shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def dhash(path, size=8) -> int:
    from PIL import Image
    img = Image.open(path).convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
    px = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (1 if px[r * (size + 1) + c] > px[r * (size + 1) + c + 1] else 0)
    return bits


def hamming(a, b) -> int:
    return bin(a ^ b).count("1")


def _other_runs(root, me, max_runs):
    if not root.is_dir():
        return []
    skip = str(me.resolve())
    dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.name, reverse=True)
    # Sirf mukammal runs (result.json), taake fail hui purani koshish rukawat na bane
    return [d for d in dirs if str(d.resolve()) != skip and (d / "result.json").is_file()][:max_runs]


def _safe_hash(path):
    try:
        return dhash(path) if Path(path).is_file() else None
    except Exception:  # noqa: BLE001
        return None


def _clip_ids(run):
    data = core.read_json(run / "clips.json")
    ids = set()
    if isinstance(data, list):
        for c in data:
            try:
                ids.add(int(c["clip_id"]))
            except (KeyError, TypeError, ValueError):
                continue
    return ids


def check_similarity(run_dir, *, runs_root=None, db_path=None, max_runs=300) -> dict:
    run = Path(run_dir)
    poem = core.read_json(run / core.POEM_FILE)
    if not isinstance(poem, dict):
        raise core.ShayariError("shayari_poem.json nahi mili")
    root = Path(runs_root) if runs_root else Path(settings.output_dir) / "runs"
    mine_text = poem.get("text", "")
    my_music = core.read_json(run / "shayari_music.json")
    my_hash = _safe_hash(run / "thumbnail.jpg")
    blocking, warnings = [], []
    checked = 0
    for d in _other_runs(root, run, max_runs):
        checked += 1
        other_poem = core.read_json(d / core.POEM_FILE)
        other_text = other_poem.get("text", "") if isinstance(other_poem, dict) else compliance.script_text(d)
        sim = text_similarity(mine_text, other_text)
        if sim >= TEXT_BLOCK:
            blocking.append("text %s se %.0f%% milta hai" % (d.name, sim * 100))
        elif sim >= TEXT_WARN:
            warnings.append("text %s se %.0f%% milta hai" % (d.name, sim * 100))
        om = core.read_json(d / "shayari_music.json")
        if isinstance(my_music, dict) and isinstance(om, dict):
            if my_music.get("seed") is not None and my_music.get("seed") == om.get("seed"):
                blocking.append("music %s ke bilkul barabar hai (same seed)" % d.name)
            elif (my_music.get("key"), my_music.get("bpm"), my_music.get("progression")) == \
                    (om.get("key"), om.get("bpm"), om.get("progression")):
                warnings.append("music ki key/bpm/chords %s se milti hain" % d.name)
        if my_hash is not None:
            oh = _safe_hash(d / "thumbnail.jpg")
            if oh is not None and hamming(my_hash, oh) <= HASH_NEAR:
                warnings.append("thumbnail %s se milta julta hai" % d.name)
    from app.services import shayari_audiofp as afp
    my_fp = afp.fingerprint(run / "music" / "shayari_music.wav")
    if my_fp is not None:
        for d in _other_runs(root, run, max_runs):
            score = afp.similarity(my_fp, afp.fingerprint(d / "music" / "shayari_music.wav"))
            if score >= afp.AUDIO_BLOCK:
                blocking.append("music ki dhun %s se %.0f%% milti hai" % (d.name, score * 100))
            elif score >= afp.AUDIO_WARN:
                warnings.append("music ki dhun %s se %.0f%% milti julti hai" % (d.name, score * 100))
    mine_ids = _clip_ids(run)
    if mine_ids:
        used = scenes_mod.used_clip_ids(db_path, root, exclude_run=run)
        share = len(mine_ids & used) / len(mine_ids)
        if share >= CLIP_WARN:
            warnings.append("%.0f%% clips pichli videos mein bhi lagi hain" % (share * 100))
    report = {"ok": not blocking, "blocking": blocking, "warnings": warnings, "checked_runs": checked,
              "note": "Ye jaanch monetization ki guarantee nahi. Gemini grounded check abhi nahi."}
    core.write_json(run / REPORT_FILE, report)
    return report