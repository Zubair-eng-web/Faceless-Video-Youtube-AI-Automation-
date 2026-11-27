"""Public publishing se pehle jaanch: python -m scripts.preflight_public. Kuch badalta nahi."""
from datetime import date

from app.api.auth import load_token
from app.core import db, db_publish
from app.core.config import BASE_DIR, settings
from app.services import app_settings as aps


def line(level, text):
    print(f"[{level:<4}] {text}")


def main():
    cfg = aps.get_app_settings()
    problems = 0

    secret = BASE_DIR / "client_secret.json"
    line("OK" if secret.is_file() else "FAIL", "client_secret.json " + ("maujood" if secret.is_file() else "nahi mili"))
    problems += 0 if secret.is_file() else 1

    tokens = BASE_DIR / "data" / "tokens"
    has_tokens = tokens.is_dir() and any(tokens.iterdir())
    line("OK" if has_tokens else "FAIL", "YouTube token " + ("maujood" if has_tokens else "nahi mila: scripts.connect_youtube chalayen"))
    problems += 0 if has_tokens else 1

    line("OK" if load_token() else "WARN", "API_TOKEN " + ("set hai" if load_token() else "khali hai, API par login nahi"))

    path = settings.db_path
    db.init_db(path)
    channels = db.list_channels(path)
    line("OK" if channels else "FAIL", f"Channels: {len(channels)}")
    problems += 0 if channels else 1

    counts = {}
    for v in db.list_videos(path, None, None, 200):
        counts[v["status"]] = counts.get(v["status"], 0) + 1
    line("INFO", f"Videos: {counts}")
    today = db_publish.published_today(path, date.today().isoformat())
    line("INFO", f"Aaj publish: {today} / limit {cfg['DAILY_UPLOAD_LIMIT']}")

    line("INFO", f"DEFAULT_PRIVACY = {cfg['DEFAULT_PRIVACY']}, AUTO_PUBLISH = {cfg['AUTO_PUBLISH']}, LONG_AUTO_APPROVE = {cfg['LONG_AUTO_APPROVE']}")
    if cfg["DEFAULT_PRIVACY"] == "public" and cfg["LONG_AUTO_APPROVE"]:
        line("FAIL", "public + LONG_AUTO_APPROVE ek sath: bina review ke video public ho sakti hai")
        problems += 1
    if cfg["DEFAULT_PRIVACY"] == "public" and cfg["AUTO_PUBLISH"]:
        line("WARN", "public + AUTO_PUBLISH: schedule wali approved videos khud public hongi")
    if cfg["DEFAULT_PRIVACY"] == "private":
        line("INFO", "Abhi sab uploads private hain (audit se pehle ye normal hai)")

    print()
    print("Audit ke liye khud check karein (code se nahi hota):")
    print(" - Google Cloud mein app Published hai (Testing nahi)")
    print(" - Privacy policy aur app ki wazahat tayar hai")
    print(" - Approve se pehle har video khud dekhi jati hai")
    print(" - Content original hai, mass-produced jaisa nahi lagta")
    print()
    print("Natija:", "tayar" if problems == 0 else f"{problems} masla(e) pehle theek karein")


if __name__ == "__main__":
    main()
