import json
from PIL import Image

from app.services import shayari_similarity as sim

TEXT = "the night is quiet and slow my heart is soft and low the moon is far away"


def _run(root, name, text, seed=1, finished=True, gradient=0):
    d = root / name
    d.mkdir(parents=True)
    (d / "shayari_poem.json").write_text(json.dumps({"text": text}), encoding="utf-8")
    (d / "shayari_music.json").write_text(json.dumps({"seed": seed, "key": "C major", "bpm": 70 + seed,
                                                       "progression": [0, 5, 3, 4]}), encoding="utf-8")
    img = Image.new("L", (64, 64))
    img.putdata([(x * 4 + gradient) % 256 for y in range(64) for x in range(64)])
    img.save(d / "thumbnail.jpg")
    if finished:
        (d / "result.json").write_text("{}", encoding="utf-8")
    return d


def test_text_similarity_basic():
    assert sim.text_similarity(TEXT, TEXT) == 1.0
    assert sim.text_similarity(TEXT, "completely different words here for sure okay") == 0.0


def test_dhash_same_image_zero():
    img = Image.new("L", (64, 64))
    img.putdata([(x * 4) % 256 for y in range(64) for x in range(64)])
    img.save("a.png")
    assert sim.hamming(sim.dhash("a.png"), sim.dhash("a.png")) == 0


def test_duplicate_poem_and_music_blocks(tmp_path):
    runs = tmp_path / "runs"
    _run(runs, "old", TEXT, seed=5)
    me = _run(runs, "new", TEXT, seed=5, finished=False)
    rep = sim.check_similarity(me, runs_root=runs)
    assert not rep["ok"]
    assert any("text" in b for b in rep["blocking"])
    assert any("music" in b for b in rep["blocking"])


def test_unfinished_old_run_is_ignored(tmp_path):
    runs = tmp_path / "runs"
    _run(runs, "failed_try", TEXT, finished=False)
    me = _run(runs, "new", TEXT, seed=9, finished=False)
    assert sim.check_similarity(me, runs_root=runs)["ok"]


def test_different_poem_ok_and_report_written(tmp_path):
    runs = tmp_path / "runs"
    _run(runs, "old", "alpha beta gamma delta epsilon zeta eta theta iota kappa", seed=2, gradient=100)
    me = _run(runs, "new", TEXT, seed=9, finished=False)
    rep = sim.check_similarity(me, runs_root=runs)
    assert rep["ok"] and (me / sim.REPORT_FILE).exists()