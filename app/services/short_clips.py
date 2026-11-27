"""Shorts clips: Pixabay + Pexels (9:16 ko tarjih) aur AI image fallback.
Interface pixabay.collect_clips jaisa hi hai, taake pipeline aur redo na tootein."""
import time

from app.core.config import settings
from app.services import stock
from app.services.pixabay import PixabayError, SceneClip, pick_best, query_options


def _default_search(q, client, api_key=None, cache_dir=None, sleep=time.sleep):
    return stock.search_videos(q, client, api_key=api_key, cache_dir=cache_dir, sleep=sleep,
                               orientation="portrait")


def collect_short_clips(board, client, api_key=None, cache_dir=None, max_scenes=None, sleep=time.sleep,
                        search_fn=None, download_fn=None, ai_fn=None, progress=print, veo_fn=None) -> list[SceneClip]:
    """Har scene ke liye ek alag clip. Stock na mile to AI image (agar AI_IMAGE_FALLBACK=true), warna error."""
    search_fn = search_fn or _default_search
    download_fn = download_fn or stock.download_clip
    if ai_fn is None and getattr(settings, "ai_image_fallback", False):
        from app.services import ai_image
        ai_fn = ai_image.make_scene_clip_fn(
            cache_dir or settings.cache_dir,
            max_images=getattr(settings, "ai_image_max_per_video", 6),
            width=settings.video_width, height=settings.video_height, log=progress)

    if veo_fn is None and getattr(settings, "veo_enabled", False):
        from app.services import veo_clip
        veo_fn = veo_clip.make_scene_clip_fn(cache_dir or settings.cache_dir, width=settings.video_width,
                                             height=settings.video_height, log=progress)
    used: set[int] = set()
    result: list[SceneClip] = []
    for scene in board.scenes[:max_scenes]:
        if veo_fn is not None and (vclip := veo_fn(scene, board)) is not None:
            used.add(vclip.clip_id)
            progress(f"Scene {scene.number}: Veo clip use hui (synthetic content disclosure dekh lein)")
            result.append(vclip)
            continue
        chosen, used_query, errors = None, "", 0
        for q in query_options(scene.search_query, board.title):
            try:
                candidates = search_fn(q, client, api_key=api_key, cache_dir=cache_dir, sleep=sleep)
            except Exception:  # noqa: BLE001 - ek query fail ho to agli
                errors += 1
                continue
            chosen = pick_best(candidates, scene.duration, used)
            if chosen:
                used_query = q
                break

        if chosen:
            path = download_fn(chosen, client, cache_dir=cache_dir, sleep=sleep)
            used.add(chosen.id)
            clip = SceneClip(
                scene_number=scene.number, clip_id=chosen.id, path=str(path), query=used_query,
                width=chosen.width, height=chosen.height, duration=chosen.duration,
                portrait=chosen.is_portrait, page_url=chosen.page_url,
                author=getattr(chosen, "author", ""),
                provider=getattr(chosen, "provider", "Pixabay"),
                license=getattr(chosen, "license", "Pixabay License"))
        elif ai_fn is not None and (ai_clip := ai_fn(scene, board)) is not None:
            used.add(ai_clip.clip_id)
            clip = ai_clip
            progress(f"Scene {scene.number}: AI image use hui (YouTube par synthetic content disclosure dekh lein)")
        else:
            extra = f" ({errors} search fail hui)" if errors else ""
            raise PixabayError(f"Scene {scene.number} ke liye koi clip nahi mila ('{scene.search_query}'){extra}")
        result.append(clip)
    return result
