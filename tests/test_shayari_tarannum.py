from app.services import shayari_music as m
from app.services import shayari_voice as v


def test_melodic_music_has_more_melody_notes():
    a = m.compose("sad", 5, 30, 7, melodic=False)
    b = m.compose("sad", 5, 30, 7, melodic=True)
    count = lambda c: sum(1 for n in c["notes"] if n.voice == "melody")
    assert count(b) >= count(a)


def test_tarannum_pitch_pattern_is_defined():
    assert len(v.TARANNUM_PITCH) >= 3
    assert v.delivery_profile("sad", 5, {"rate_pct": -30})["rate_pct"] == -30