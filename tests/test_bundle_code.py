from pathlib import Path

from scripts import bundle_code as b


def test_secret_names():
    for name in (".env", ".env.local", "client_secret.json", "key.pem", "x.key"):
        assert b.is_secret(Path(name))
    assert not b.is_secret(Path("token_crypto.py"))


def test_redact_keys():
    text, n = b.redact("k = 'AIza" + "a" * 35 + "' and sk-" + "b" * 25)
    assert n == 2 and "AIza" not in text and "REDACTED" in text


def test_collect_skips_venv_and_tests():
    files = [str(f.relative_to(b.ROOT)) for f in b.collect(["app"], False)]
    assert files and not any(".venv" in f or "__pycache__" in f for f in files)
    assert not any(f.endswith(".env") for f in files)