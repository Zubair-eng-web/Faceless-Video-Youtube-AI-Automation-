from dashboard import yt_connect as y


def test_messages():
    assert y.result_message("ok")[0] == "success"
    assert y.result_message("error")[0] == "error"
    assert y.result_message(None) is None
    assert y.result_message("zzz") is None
