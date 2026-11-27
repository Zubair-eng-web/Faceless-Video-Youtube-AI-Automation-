import pytest
from googleapiclient.errors import HttpError

from app.services import comment_drafts as cd


class _Exec:
    def __init__(self, r=None, exc=None): self.r, self.exc = r, exc
    def execute(self):
        if self.exc:
            raise self.exc
        return self.r


class _Resp:
    def __init__(self, status): self.status = status; self.reason = "x"


class _Svc:
    def __init__(self, items=None, fail=False):
        self.items, self.fail, self.inserted = items or [], fail, []
    def commentThreads(self): return self
    def comments(self): return self
    def list(self, **kw):
        self.list_kw = kw
        return _Exec({"items": self.items})
    def insert(self, **kw):
        self.inserted.append(kw)
        if self.fail:
            return _Exec(exc=HttpError(_Resp(500), b"boom"))
        return _Exec({"id": "reply1"})


def _item(cid, text, replies=0):
    return {"id": cid, "snippet": {"totalReplyCount": replies, "topLevelComment": {"snippet": {
        "authorDisplayName": "Ali", "textOriginal": text}}}}


class _Client:
    def __init__(self, reply="Shukriya!", skip=False, fail=False):
        self.reply, self.skip, self.fail, self.calls = reply, skip, fail, 0
    def generate_json(self, prompt, schema, system=None, temperature=0.9):
        self.calls += 1
        if self.fail:
            raise RuntimeError("gemini down")
        return schema(reply=self.reply, skip=self.skip)


COMMENTS = [{"comment_id": "c1", "author": "Ali", "text": "Great video"},
            {"comment_id": "c2", "author": "Sara", "text": "Nice"}]


def test_fetch_skips_replied_and_empty():
    svc = _Svc([_item("a", "hi"), _Item if False else _item("b", "x", replies=2), _item("c", "  ")])
    out = cd.fetch_comments(svc, "yt1")
    assert [c["comment_id"] for c in out] == ["a"]
    assert svc.list_kw["videoId"] == "yt1"


def test_draft_is_idempotent_and_pending(tmp_path):
    db = tmp_path / "t.db"
    cl = _Client()
    assert cd.draft_comments(db, 1, COMMENTS, cl)["drafted"] == 2
    again = cd.draft_comments(db, 1, COMMENTS, cl)
    assert again["existing"] == 2 and cl.calls == 2
    assert {d["status"] for d in cd.list_drafts(db)} == {"pending"}


def test_skip_and_error_paths(tmp_path):
    db = tmp_path / "t.db"
    assert cd.draft_comments(db, 1, COMMENTS, _Client(skip=True))["skipped"] == 2
    db2 = tmp_path / "t2.db"
    s = cd.draft_comments(db2, 1, COMMENTS, _Client(fail=True))
    assert s["errors"] == 2 and cd.list_drafts(db2) == []


def test_max_new_limit(tmp_path):
    many = [{"comment_id": f"c{i}", "author": "a", "text": "t"} for i in range(30)]
    s = cd.draft_comments(tmp_path / "t.db", 1, many, _Client(), max_new=5)
    assert s["drafted"] == 5


def test_cannot_post_without_approval(tmp_path):
    db = tmp_path / "t.db"
    cd.draft_comments(db, 1, COMMENTS, _Client())
    svc = _Svc()
    with pytest.raises(cd.CommentError):
        cd.post_approved(db, 1, svc)
    assert svc.inserted == []


def test_approve_edit_then_post(tmp_path):
    db = tmp_path / "t.db"
    cd.draft_comments(db, 1, COMMENTS, _Client())
    cd.approve(db, 1, "Mera apna jawab")
    svc = _Svc()
    res = cd.post_approved(db, 1, svc)
    assert res["status"] == "posted" and res["reply_id"] == "reply1"
    assert svc.inserted[0]["body"]["snippet"] == {"parentId": "c1", "textOriginal": "Mera apna jawab"}
    with pytest.raises(cd.CommentError):
        cd.post_approved(db, 1, svc)          # dobara post nahi
    assert len(svc.inserted) == 1


def test_failed_post_can_be_retried(tmp_path):
    db = tmp_path / "t.db"
    cd.draft_comments(db, 1, COMMENTS, _Client())
    cd.approve(db, 1)
    with pytest.raises(Exception):
        cd.post_approved(db, 1, _Svc(fail=True))
    assert cd.list_drafts(db, status="failed")[0]["id"] == 1
    cd.approve(db, 1)
    assert cd.post_approved(db, 1, _Svc())["status"] == "posted"


def test_reject_blocks_post(tmp_path):
    db = tmp_path / "t.db"
    cd.draft_comments(db, 1, COMMENTS, _Client())
    cd.reject(db, 2)
    with pytest.raises(cd.CommentError):
        cd.post_approved(db, 2, _Svc())
