"""Pexels se stock video (free API): search, behtareen file chunna, cache ke saath download."""
import hashlib
import json
import re
import time
from pathlib import Path

import httpx

from app.core.config import settings
from app.services.pixabay import ClipCandidate

API_URL = "https://api.pexels.com/videos/search"
ID_OFFSET = 1_000_000_000   # Pexels ki id Pixabay ki id se na takraye
TARGET_SHORT_SIDE = 1080
SEARCH_CACHE_SECONDS = 24 * 3600
MAX_PER_PAGE = 80
HOURLY_LIMIT = 190          # Pexels ki default hadd lagbhag 200 requests/ghanta
BLOCK_SECONDS = 900         # 429 ya key reject par itni der Pexels band, Pixabay chale


class PexelsError(RuntimeError):
    pass


class StockCandidate(ClipCandidate):
    provider: str = "Pexels"
    license: str = "Pexels License"


_request_times: list[float] = []
_blocked_until = 0.0


def reset_limits() -> None:
    global _blocked_until
    _blocked_until = 0.0
    _request_times.clear()


def _check_budget(now) -> None:
    t = now()
    if t < _blocked_until:
        raise PexelsError("Pexels abhi band (rate limit ya key ka masla), Pixabay par chal rahe hain")
    while _request_times and t - _request_times[0] > 3600:
        _request_times.pop(0)
    if len(_request_times) >= HOURLY_LIMIT:
        raise PexelsError("Pexels ki ghante ki hadd ke qareeb, Pixabay par chal rahe hain")
    _request_times.append(t)


def _tags_from_url(url: str) -> str:
    m = re.search(r"/video/([^/]+?)(?:-\d+)?/?$", url or "")
    return m.group(1).replace("-", " ") if m else ""


def parse_video(video: dict) -> StockCandidate | None:
    """Ek Pexels result se sahi mp4: jis ka chhota side 1080+ ho un mein sab se chhota, warna sab se bara."""
    if "id" not in video:
        return None
    files = []
    for f in video.get("video_files") or []:
        link = f.get("link") or ""
        w, h = int(f.get("width") or 0), int(f.get("height") or 0)
        if link and w > 0 and h > 0 and (f.get("file_type") or "video/mp4") == "video/mp4":
            files.append((link, w, h))
    if not files:
        return None
    big = [x for x in files if min(x[1], x[2]) >= TARGET_SHORT_SIDE]
    if big:
        url, w, h = min(big, key=lambda x: x[1] * x[2])
    else:
        url, w, h = max(files, key=lambda x: x[1] * x[2])
    page_url = video.get("url", "") or ""
    return StockCandidate(
        id=ID_OFFSET + int(video["id"]),
        page_url=page_url,
        tags=_tags_from_url(page_url),
        duration=float(video.get("duration") or 0),
        url=url,
        width=w,
        height=h,
        author=str((video.get("user") or {}).get("name") or ""),
    )


def _cache_file(cache_dir: Path, query: str, orientation, per_page: int) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower()).strip("_")[:40] or "query"
    digest = hashlib.sha1(f"{query.lower()}|{orientation or ''}|{per_page}".encode("utf-8")).hexdigest()[:8]
    return Path(cache_dir) / "pexels_search" / f"{slug}_{digest}.json"


def _fetch(client, key, query, per_page, orientation, max_attempts, sleep, now) -> dict:
    global _blocked_until
    params = {"query": query, "per_page": per_page}
    if orientation:
        params["orientation"] = orientation
    headers = {"Authorization": key}
    last_error = None
    for attempt in range(1, max_attempts + 1):
        _check_budget(now)
        try:
            response = client.get(API_URL, params=params, headers=headers)
        except httpx.HTTPError as exc:
            last_error = exc
        else:
            code = response.status_code
            if code == 200:
                try:
                    return response.json()
                except ValueError as exc:
                    last_error = exc
            elif code in (401, 403):
                _blocked_until = now() + BLOCK_SECONDS
                raise PexelsError(f"Pexels ne key reject ki ({code}): {str(response.text)[:200]}")
            elif code == 429:
                _blocked_until = now() + BLOCK_SECONDS
                raise PexelsError("Pexels rate limit (429): kuch der sirf Pixabay")
            else:
                last_error = PexelsError(f"HTTP {code}")
        if attempt < max_attempts:
            sleep(3.0 * attempt)
    raise PexelsError(f"Pexels {max_attempts} koshish ke baad bhi fail: {last_error}")


def search_videos(query, client, api_key=None, cache_dir=None, per_page=20, max_attempts=3,
                  sleep=time.sleep, now=time.time, orientation=None) -> list[StockCandidate]:
    key = api_key or getattr(settings, "pexels_api_key", "")
    if not key:
        raise PexelsError("PEXELS_API_KEY .env me nahi mili")
    query = " ".join(query.split())[:100]
    if not query:
        return []
    per_page = max(1, min(int(per_page), MAX_PER_PAGE))

    cache_file = _cache_file(Path(cache_dir or settings.cache_dir), query, orientation, per_page)
    data = None
    if cache_file.exists() and now() - cache_file.stat().st_mtime < SEARCH_CACHE_SECONDS:
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
        except ValueError:
            data = None
    if data is None:
        data = _fetch(client, key, query, per_page, orientation, max_attempts, sleep, now)
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(data), encoding="utf-8")

    result = []
    for video in data.get("videos", []):
        parsed = parse_video(video)
        if parsed:
            result.append(parsed)
    return result


def download_clip(candidate, client, cache_dir=None, max_attempts: int = 3, sleep=time.sleep) -> Path:
    folder = Path(cache_dir or settings.cache_dir) / "clips"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"pexels_{candidate.id - ID_OFFSET}.mp4"
    if path.exists() and path.stat().st_size > 0:
        return path

    tmp = path.with_suffix(".part")
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            with client.stream("GET", candidate.url, follow_redirects=True) as response:
                response.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in response.iter_bytes():
                        f.write(chunk)
            if tmp.stat().st_size == 0:
                raise PexelsError("Download ki hui file khali hai")
            tmp.replace(path)
            return path
        except Exception as exc:
            last_error = exc
            tmp.unlink(missing_ok=True)
            if attempt < max_attempts:
                sleep(2.0 * attempt)
    raise PexelsError(f"Pexels clip {candidate.id - ID_OFFSET} download {max_attempts} koshish ke baad bhi fail: {last_error}")
