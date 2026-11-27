from dashboard import videos_page as vp


class Fake:
    def __init__(self, fail=None):
        self.fail, self.calls = fail, []

    def delete_video(self, vid, force=False):
        if self.fail:
            raise RuntimeError(self.fail)
        self.calls.append((vid, force))
        return {"deleted": True}


def test_kind_of():
    assert vp.kind_of({"duration": 31}) == "Short"
    assert vp.kind_of({"duration": 590}) == "Long"
    assert vp.kind_of({}) == "Short"


def test_can_delete():
    assert not vp.can_delete("generating") and not vp.can_delete("publishing")
    assert vp.can_delete("ready") and vp.can_delete("failed") and vp.can_delete("published")


def test_remove_ok_and_force_for_live():
    c = Fake()
    assert vp.remove_video(c, {"id": 3, "status": "published"}) is None
    assert vp.remove_video(c, {"id": 4, "status": "ready"}) is None
    assert c.calls == [(3, True), (4, False)]


def test_remove_error_text():
    assert vp.remove_video(Fake("band hai"), {"id": 1, "status": "ready"}) == "band hai"