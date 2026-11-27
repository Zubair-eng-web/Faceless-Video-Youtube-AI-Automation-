"""Pixabay aur Pexels dono se clips: ek hi search/download interface."""
import time

from app.core.config import settings
from app.services import pexels
from app.services import pixabay as px


def _interleave(a: list, b: list) -> list:
    out = []
    for i in range(max(len(a), len(b))):
        if i < len(a):
            out.append(a[i])
        if i < len(b):
            out.append(b[i])
    return out


def search_videos(query, client, api_key=None, cache_dir=None, per_page=20, max_attempts=3,
                  sleep=time.sleep, now=time.time, pexels_key=None, orientation=None):
    """Dono sources ki clips baari baari. Ek fail ho to doosri; dono fail hon to error."""
    if pexels_key is None:
        pexels_key = getattr(settings, "pexels_api_key", "")
    pix, pex, errors = [], [], []
    try:
        pix = px.search_videos(query, client, api_key=api_key, cache_dir=cache_dir, per_page=per_page,
                               max_attempts=max_attempts, sleep=sleep, now=now)
    except px.PixabayError as exc:
        errors.append(exc)
    if pexels_key:
        try:
            pex = pexels.search_videos(query, client, api_key=pexels_key, cache_dir=cache_dir, per_page=per_page,
                                       max_attempts=max_attempts, sleep=sleep, now=now, orientation=orientation)
        except pexels.PexelsError as exc:
            errors.append(exc)
    merged = _interleave(pix, pex)
    if not merged and errors:
        raise errors[0]
    return merged


def search_landscape(query, client, **kwargs):
    """Long-form: Pexels par landscape (16:9) ko tarjih."""
    kwargs.setdefault("orientation", "landscape")
    return search_videos(query, client, **kwargs)


def download_clip(candidate, client, cache_dir=None, max_attempts: int = 3, sleep=time.sleep):
    if getattr(candidate, "provider", "Pixabay") == "Pexels":
        return pexels.download_clip(candidate, client, cache_dir=cache_dir, max_attempts=max_attempts, sleep=sleep)
    return px.download_clip(candidate, client, cache_dir=cache_dir, max_attempts=max_attempts, sleep=sleep)
