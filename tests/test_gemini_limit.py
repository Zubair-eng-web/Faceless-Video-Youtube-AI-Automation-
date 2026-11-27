import pytest

from app.core import db, db_limits
from app.core.context import CURRENT_USER
from app.services import gemini_client as gc

U = {"id": "u1", "email": "a@x.com", "role": "user"}
ADMIN = {"id": "a1", "email": "b@x.com", "role": "admin"}


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    return p


def test_counts_for_user_and_blocks_at_limit(path):
    db_limits.set_limits(path, "u1", 5, 2)
    tok = CURRENT_USER.set(U)
    try:
        gc._count_usage(path)
        gc._count_usage(path)
        with pytest.raises(gc.GeminiError):
            gc._count_usage(path)
    finally:
        CURRENT_USER.reset(tok)
    assert db_limits.gemini_today(path, "u1") == 2


def test_admin_and_no_user_not_counted(path):
    gc._count_usage(path)
    tok = CURRENT_USER.set(ADMIN)
    try:
        gc._count_usage(path)
    finally:
        CURRENT_USER.reset(tok)
    assert db_limits.gemini_today(path, "a1") == 0


class Resp:
    text = '{"x": 1}'


class Models:
    def generate_content(self, **kw):
        return Resp()


class Fake:
    models = Models()


def test_generate_json_counts_once(path, monkeypatch):
    from pydantic import BaseModel

    class S(BaseModel):
        x: int

    monkeypatch.setattr(gc.settings, "db_path", path)
    db_limits.set_limits(path, "u1", 5, 10)
    c = gc.GeminiClient(client=Fake(), max_attempts=2, base_delay=0, sleep=lambda s: None)
    tok = CURRENT_USER.set(U)
    try:
        assert c.generate_json("hi", S).x == 1
    finally:
        CURRENT_USER.reset(tok)
    assert db_limits.gemini_today(path, "u1") == 1
