"""Licensed background-music catalog, mood matching, and track selection."""
import json
import random
import re
import threading
from collections import deque
from pathlib import Path

AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg"}
MOODS = ("calm", "upbeat", "dramatic", "mysterious", "inspiring")
CATALOG_FILE = "library.json"

CATEGORIES = [
    {"id": "cinematic-epic", "name": "Cinematic & Epic"},
    {"id": "emotional-sad", "name": "Emotional & Sad"},
    {"id": "romantic-love", "name": "Romantic & Love"},
    {"id": "motivational-inspirational", "name": "Motivational & Inspirational"},
    {"id": "horror-suspense", "name": "Horror & Suspense"},
    {"id": "mystery-dark-ambient", "name": "Mystery & Dark Ambient"},
    {"id": "documentary-news", "name": "Documentary & News"},
    {"id": "corporate-professional", "name": "Corporate & Professional"},
    {"id": "relaxing-meditation", "name": "Relaxing & Meditation"},
    {"id": "nature-atmospheric", "name": "Nature & Atmospheric"},
    {"id": "fantasy-adventure", "name": "Fantasy & Adventure"},
    {"id": "comedy-funny", "name": "Comedy & Funny"},
    {"id": "lofi-chill", "name": "Lo-fi & Chill"},
    {"id": "dramatic-piano", "name": "Dramatic & Emotional Piano"},
    {"id": "tension-thriller", "name": "Tension & Thriller"},
    {"id": "storytelling-poetry", "name": "Storytelling & Poetry"},
    {"id": "spiritual-peaceful", "name": "Spiritual & Peaceful"},
    {"id": "action-energetic", "name": "Action & Energetic"},
]

KEYWORDS = {
    "dramatic": ["shocking", "war", "danger", "deadly", "disaster", "explosion", "crash", "terrifying",
                 "intense", "cinematic", "epic", "dramatic", "emotional", "piano"],
    "mysterious": ["mystery", "mysterious", "secret", "hidden", "unknown", "ancient", "strange", "unexplained",
                   "eerie", "dark", "ambient"],
    "calm": ["sleep", "relax", "peaceful", "rain", "calm", "meditation", "serene", "gentle", "quiet"],
    "upbeat": ["fun", "amazing", "funny", "party", "best", "top ", "hack", "trick", "crazy", "cheerful", "joyful"],
    "inspiring": ["success", "motivation", "dream", "growth", "habit", "mindset", "discipline", "inspire"],
    "romantic": ["romance", "romantic", "love", "wedding", "relationship", "affection"],
    "sad": ["sad", "grief", "loss", "heartbreak", "sorrow", "mourning", "tragic", "tears"],
    "horror": ["horror", "haunting", "ghost", "creepy", "nightmare", "fear", "suspense"],
    "corporate": ["business", "corporate", "company", "professional", "startup", "technology", "finance"],
    "nature": ["nature", "ocean", "forest", "wildlife", "mountain", "river", "earth", "weather", "landscape",
               "planet", "sunset", "atmospheric"],
    "fantasy": ["fantasy", "adventure", "magic", "myth", "dragon", "quest", "medieval"],
    "lofi": ["lo-fi", "lofi", "chill", "study", "focus", "late night"],
    "spiritual": ["spiritual", "prayer", "faith", "sacred", "divine", "mindfulness"],
    "documentary": ["documentary", "news", "report", "history", "investigation", "explainer", "interview"],
    "action": ["action", "chase", "race", "sport", "fight", "power", "energetic", "battle"],
    "comedy": ["comedy", "comic", "humor", "humour", "joke", "funny", "playful"],
    "tension": ["tension", "thriller", "urgent", "threat", "crime", "investigation", "suspense"],
    "storytelling": ["story", "storytelling", "poetry", "poem", "narrative", "tale"],
}

_RECENT = deque(maxlen=5)
_RECENT_LOCK = threading.Lock()


def _catalog(music_dir):
    root = Path(music_dir)
    path = root / CATALOG_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Music catalog could not be read: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("tracks"), list):
        raise ValueError("Music catalog has an invalid format")
    return data


def _track_path(root: Path, track_id: str) -> Path | None:
    rel = Path(str(track_id))
    if rel.is_absolute() or any(part in ("", ".", "..") for part in rel.parts):
        return None
    target = (root / rel).resolve()
    resolved_root = root.resolve()
    if resolved_root not in target.parents or target.suffix.lower() not in AUDIO_EXT:
        return None
    return target


def library_tracks(music_dir, include_unverified=True) -> list[dict]:
    root = Path(music_dir)
    data = _catalog(root)
    rows = []
    known = set()
    if data is not None:
        for source in data["tracks"]:
            if not isinstance(source, dict) or not source.get("id"):
                continue
            track_id = str(source["id"]).replace("\\", "/")
            path = _track_path(root, track_id)
            if path is None or not path.is_file():
                continue
            known.add(path.resolve())
            rows.append({**source, "id": track_id, "path": str(path),
                         "file_size": path.stat().st_size,
                         "license_status": source.get("license_status", "unverified")})
    if include_unverified and root.is_dir():
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in AUDIO_EXT or path.resolve() in known:
                continue
            if path.name == CATALOG_FILE:
                continue
            rows.append({"id": path.relative_to(root).as_posix(), "path": str(path),
                         "title": path.stem, "artist": "", "description": "Local audio file; license not recorded.",
                         "categories": [], "duration_seconds": None, "license": "Unknown / unverified",
                         "license_status": "unverified", "file_size": path.stat().st_size})
    return rows


def path_for_track(music_dir, track_id: str, require_license=False) -> Path:
    root = Path(music_dir)
    path = _track_path(root, track_id)
    if path is None or not path.is_file():
        raise ValueError("Music track was not found in the library")
    rows = library_tracks(root)
    row = next((item for item in rows if item["id"] == str(track_id).replace("\\", "/")), None)
    if row is None:
        raise ValueError("Music track was not found in the library")
    if require_license and row.get("license_status") != "verified":
        raise ValueError("This music track does not have a verified license")
    return path


def track_for_path(music_dir, path) -> dict | None:
    resolved = Path(path).resolve()
    return next((row for row in library_tracks(music_dir, include_unverified=False)
                 if Path(row["path"]).resolve() == resolved), None)


def track_mood(path, root) -> str | None:
    p = Path(path)
    try:
        rel = p.relative_to(root)
        if len(rel.parts) > 1 and rel.parts[0].lower() in MOODS:
            return rel.parts[0].lower()
    except ValueError:
        pass
    prefix = re.split(r"[_\- ]", p.stem.lower())[0]
    return prefix if prefix in MOODS else None


def list_tracks(music_dir) -> dict[str, list[Path]]:
    root = Path(music_dir)
    data = _catalog(root)
    out: dict[str, list[Path]] = {}
    if data is not None:
        for row in library_tracks(root, include_unverified=False):
            if row.get("license_status") != "verified":
                continue
            moods = row.get("moods") or ([row.get("mood")] if row.get("mood") else ["calm"])
            for mood in moods:
                out.setdefault(str(mood), []).append(Path(row["path"]))
        return out
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in AUDIO_EXT:
            out.setdefault(track_mood(p, root) or "any", []).append(p)
    return out


def mood_from_text(text: str, default: str = "calm") -> str:
    low = (text or "").lower()
    scores = {m: sum(low.count(k) for k in kws) for m, kws in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else default


def recommend_track(music_dir, text: str) -> dict | None:
    rows = [row for row in library_tracks(music_dir, include_unverified=False)
            if row.get("license_status") == "verified"]
    if not rows:
        return None
    mood = mood_from_text(text)
    matched = [row for row in rows if mood in row.get("moods", [])]
    choice = (matched or rows)[0]
    return {key: value for key, value in choice.items() if key != "path"} | {"matched_mood": mood}


def plan_music_segments(scene_texts, durations, music_dir, mode="auto", track_id=None, rng=random,
                        fallback_text="") -> list[dict]:
    """Choose one track for each contiguous mood section, or one manually selected track."""
    if mode == "off":
        return []
    total = round(sum(durations), 3)
    if mode == "manual":
        if not track_id:
            raise ValueError("Choose a licensed music track for manual mode")
        track = path_for_track(music_dir, track_id, require_license=True)
        return [{"path": track, "mood": "manual", "start": 0.0, "end": total}]
    if mode != "auto":
        raise ValueError("Music mode must be auto, manual, or off")

    default_mood = mood_from_text(fallback_text)
    groups = []
    offset = 0.0
    for text, duration in zip(scene_texts, durations):
        mood = mood_from_text(text, default=default_mood)
        end = round(offset + duration, 3)
        if groups and groups[-1]["mood"] == mood:
            groups[-1]["end"] = end
        else:
            groups.append({"mood": mood, "start": round(offset, 3), "end": end})
        offset = end

    planned = []
    for group in groups:
        track = pick_track(music_dir, group["mood"], rng)
        if track is not None:
            planned.append({**group, "path": track})
    return planned


def pick_track(music_dir, mood: str | None = None, rng=random) -> Path | None:
    tracks = list_tracks(music_dir)
    if not tracks:
        return None
    pool = tracks.get(mood, []) if mood else []
    if not pool:
        pool = tracks.get("any", []) or [p for values in tracks.values() for p in values]
    if not pool:
        return None
    with _RECENT_LOCK:
        candidates = [p for p in pool if str(p.resolve()) not in _RECENT] or pool
        chosen = rng.choice(candidates)
        _RECENT.append(str(chosen.resolve()))
    return chosen
