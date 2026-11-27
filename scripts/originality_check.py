"""Originality check: python -m scripts.originality_check <video id>. 1 Gemini request lagti hai."""
import sys
from pathlib import Path

from app.core import db
from app.core.config import BASE_DIR
from app.services.compliance import setting
from app.services.gemini_client import make_gemini_client
from app.services.originality import check_originality


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -m scripts.originality_check <video id>")
        return
    db_path = setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db")
    video = db.get_video(db_path, int(sys.argv[1]))
    if video is None:
        print("Video nahi mili")
        return
    rep = check_originality(dict(video), make_gemini_client())
    print(f"Score: {rep['score']}/10  verdict: {rep['verdict']}")
    for key in ("strengths", "weaknesses", "suggestions"):
        print(key.upper())
        for line in rep[key]:
            print("  -", line)


if __name__ == "__main__":
    main()