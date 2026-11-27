import json

import pytest
from cryptography.fernet import Fernet

from app.services import token_crypto as tc


def test_roundtrip_and_prefix():
    key = Fernet.generate_key().decode()
    raw = tc.encrypt_text('{"refresh_token": "rt"}', key)
    assert tc.is_encrypted(raw) and "refresh_token" not in raw
    assert json.loads(tc.decrypt_text(raw, key)) == {"refresh_token": "rt"}


def test_wrong_or_missing_key():
    raw = tc.encrypt_text("{}", Fernet.generate_key().decode())
    with pytest.raises(tc.TokenKeyError):
        tc.decrypt_text(raw, Fernet.generate_key().decode())
    with pytest.raises(tc.TokenKeyError):
        tc.decrypt_text(raw, None)


def test_save_plain_without_key_and_encrypted_with_key(tmp_path):
    p = tmp_path / "t.json"
    tc.save_token(p, '{"a": 1}')            # pytest mein get_key() None hai
    assert tc.encrypted_info(p) is None and p.read_text() == '{"a": 1}'
    key = Fernet.generate_key().decode()
    tc.save_token(p, '{"a": 1}', key=key)
    assert tc.is_encrypted(p.read_text())
    assert tc.encrypted_info(p, key=key) == {"a": 1}


def test_bad_key_format():
    with pytest.raises(tc.TokenKeyError):
        tc.encrypt_text("x", "not-a-key")
