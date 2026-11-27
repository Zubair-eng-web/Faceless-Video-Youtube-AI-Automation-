from pathlib import Path
from scripts import readme_tool as rt


def test_scan_env_patterns(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "dashboard").mkdir()
    (tmp_path / "app" / "a.py").write_text(
        'import os\nx = os.environ["AAA_ONE"]\ny = "BBB_TWO" in os.environ\nz = _flag("CCC_THREE", "1")\n',
        encoding="utf-8")
    (tmp_path / "dashboard" / "d.py").write_text('import os\nos.getenv("DDD_FOUR")\n', encoding="utf-8")
    found = rt.scan_env(tmp_path)
    assert {"AAA_ONE", "BBB_TWO", "CCC_THREE", "DDD_FOUR"} <= set(found)


def test_env_example_masks_values(tmp_path):
    (tmp_path / ".env.example").write_text("# SOME_URL=https://x.y\nFLAG_ON=true\n", encoding="utf-8")
    rows = rt.env_example_rows(tmp_path)
    assert rows["SOME_URL"][0] == "" and rows["FLAG_ON"][0] == "true"
