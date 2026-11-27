"""Alerts: Telegram message. Token/chat id .env se. Kuch bhi fail ho to khamoshi (video na rukey)."""
import os
import time

import httpx

_last: dict[str, float] = {}


def configured() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def notify(text: str, key: str | None = None, cooldown: int = 3600, client=None) -> bool:
    """True agar message gaya. Wahi `key` cooldown seconds tak dobara nahi bhejta (spam se bachao)."""
    if not configured():
        return False
    now = time.time()
    if key and now - _last.get(key, 0) < cooldown:
        return False
    try:
        c = client or httpx
        r = c.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage",
                   json={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text[:3500]}, timeout=15)
        ok = getattr(r, "status_code", 500) == 200
    except Exception:  # noqa: BLE001
        return False
    if ok and key:
        _last[key] = now
    return ok
