"""Video muqabla: python -m scripts.compare_runs. Kuch badalta nahi."""
import json
import sqlite3
from pathlib import Path

from app.core.config import BASE_DIR
from app.services.compliance import setting


def main():
    con = sqlite3.connect(setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db"))
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT id, created_at, status, language, channel_id, topic, error, run_dir "
                       "FROM videos ORDER BY id DESC LIMIT 8").fetchall()
    con.close()
    for r in rows:
        scenes = voice = "-"
        rd = r["run_dir"]
        if rd and (Path(rd) / "storyboard.json").is_file():
            try:
                sb = json.loads((Path(rd) / "storyboard.json").read_text(encoding="utf-8"))
                scenes = len(sb.get("scenes", []))
                voice = sb.get("language", "-")
            except (OSError, ValueError):
                pass
        kind = "long" if rd and (Path(rd) / "long_params.json").is_file() else "short"
        print(f"#{r['id']} {r['created_at']} {r['status']:12} {kind:5} db_lang={r['language']} "
              f"board_lang={voice} channel={r['channel_id']} scenes={scenes}")
        print(f"    topic: {(r['topic'] or '')[:70]}")
        if r["error"]:
            print(f"    error: {r['error'][:300]}")


if __name__ == "__main__":
    main()