from pathlib import Path
import json

from app.services import publisher as pub


def test_category_only_for_long_form(tmp_path):
    assert pub._category_for({"run_dir": str(tmp_path)}) is None          # Shorts: file nahi
    (tmp_path / "long_package.json").write_text(json.dumps({"metadata": {"category_id": "27"}}), encoding="utf-8")
    assert pub._category_for({"run_dir": str(tmp_path)}) == "27"
    assert pub._category_for({"run_dir": None}) is None
