"""Live test: Pexels (aur Pixabay) se search + ek clip download. Usage: python -m scripts.try_pexels "black hole space" """
import sys

import httpx

from app.core.config import settings
from app.services import pexels, stock


def main() -> int:
    query = " ".join(sys.argv[1:]) or "black hole space"
    if not getattr(settings, "pexels_api_key", ""):
        print("PEXELS_API_KEY .env mein nahi hai")
        return 1
    with httpx.Client(timeout=60) as client:
        pex = pexels.search_videos(query, client, orientation="landscape", per_page=10)
        print(f"Pexels: {len(pex)} clips for '{query}'")
        for c in pex[:5]:
            print(f"  id {c.id - pexels.ID_OFFSET} | {c.width}x{c.height} | {c.duration}s | {c.author} | {c.page_url}")
        merged = stock.search_landscape(query, client, per_page=10)
        counts: dict[str, int] = {}
        for c in merged:
            name = getattr(c, "provider", "Pixabay")
            counts[name] = counts.get(name, 0) + 1
        print("Merged:", counts)
        if pex:
            path = pexels.download_clip(pex[0], client)
            print("Download OK:", path, f"{path.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
