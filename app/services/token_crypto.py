"""YouTube tokens ko Fernet se encrypt karna. Key: .env ka TOKEN_ENCRYPTION_KEY (tests mein band)."""
import json
import os
from pathlib import Path

from app.api.auth import load_env

PREFIX = "enc1:"


class TokenKeyError(RuntimeError):
    pass


def generate_key() -> str:
    from cryptography.fernet import Fernet
    return Fernet.generate_key().decode()


def get_key():
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return None
    return load_env("TOKEN_ENCRYPTION_KEY") or None


def _fernet(key):
    from cryptography.fernet import Fernet
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except (ValueError, TypeError) as exc:
        raise TokenKeyError("TOKEN_ENCRYPTION_KEY sahi nahi hai") from exc


def encrypt_text(text: str, key) -> str:
    return PREFIX + _fernet(key).encrypt(text.encode("utf-8")).decode()


def decrypt_text(raw: str, key) -> str:
    from cryptography.fernet import InvalidToken
    if not key:
        raise TokenKeyError("Token encrypted hai lekin TOKEN_ENCRYPTION_KEY .env mein nahi hai")
    try:
        return _fernet(key).decrypt(raw[len(PREFIX):].encode()).decode("utf-8")
    except InvalidToken as exc:
        raise TokenKeyError("TOKEN_ENCRYPTION_KEY is token ki key nahi hai") from exc


def is_encrypted(raw: str) -> bool:
    return raw.startswith(PREFIX)


def save_token(path, text: str, key=None) -> None:
    key = key or get_key()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encrypt_text(text, key) if key else text, encoding="utf-8")


def encrypted_info(path, key=None):
    """Encrypted token ho to dict, warna None (purani plain file ko purana code parhta hai)."""
    raw = Path(path).read_text(encoding="utf-8")
    if not is_encrypted(raw):
        return None
    return json.loads(decrypt_text(raw, key or get_key()))
