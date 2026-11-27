"""Maujooda plain YouTube tokens ko encrypt karna (pehle backup). Chalayen: python -m scripts.encrypt_tokens"""
import shutil

from app.api.auth import ROOT, load_env
from app.services.token_crypto import PREFIX, encrypt_text, generate_key


def main():
    key = load_env("TOKEN_ENCRYPTION_KEY")
    if not key:
        key = generate_key()
        with open(ROOT / ".env", "a", encoding="utf-8") as f:
            f.write(f"\nTOKEN_ENCRYPTION_KEY={key}\n")
        print("Naya TOKEN_ENCRYPTION_KEY .env mein likh diya. Is ka alag jagah backup rakhein,")
        print("key kho gayi to tokens parhe nahi jayenge (dobara connect karna parega).")
    tokens = ROOT / "data" / "tokens"
    backup = ROOT / "data" / "tokens_backup"
    done = skipped = 0
    for f in sorted(tokens.glob("youtube_*.json")):
        raw = f.read_text(encoding="utf-8")
        if raw.startswith(PREFIX):
            skipped += 1
            continue
        backup.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, backup / f.name)
        f.write_text(encrypt_text(raw, key), encoding="utf-8")
        done += 1
    print(f"Encrypt hue: {done}, pehle se encrypted: {skipped}. Backup: {backup}")
    if done:
        print("Sab theek chalne ke baad data\\tokens_backup folder delete kar dein (us mein plain tokens hain).")


if __name__ == "__main__":
    main()
