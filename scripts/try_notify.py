"""Test alert: python -m scripts.try_notify"""
from dotenv import load_dotenv
load_dotenv()
from app.services.notify import configured, notify
if not configured():
    raise SystemExit("[FAIL] .env mein TELEGRAM_BOT_TOKEN aur TELEGRAM_CHAT_ID likhein")
print("[OK] gaya" if notify("Faceless Video AI: test alert") else "[FAIL] nahi gaya (token ya chat id check karein)")
