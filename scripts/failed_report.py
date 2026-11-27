"""Failed videos ki wajah: python -m scripts.failed_report. Kuch badalta nahi."""
import sqlite3
from pathlib import Path

from app.core.config import BASE_DIR
from app.services.compliance import setting


def main() -> None:
    db_path = setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db")
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT id, created_at, topic, error, publish_error, run_dir FROM videos "
                       "WHERE status = 'failed' ORDER BY id DESC LIMIT 6").fetchall()
    con.close()
    for r in rows:
        print(f"#{r['id']} | {r['created_at']} | {r['topic']}")
        print("   error        :", (r["error"] or "-")[:500])
        print("   publish_error:", (r["publish_error"] or "-")[:300])
        rd = r["run_dir"]
        if rd and Path(rd).is_dir():
            print("   run files    :", ", ".join(sorted(p.name for p in Path(rd).iterdir()))[:300])
        print()


if __name__ == "__main__":
    main()