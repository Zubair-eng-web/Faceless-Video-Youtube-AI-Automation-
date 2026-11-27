"""Compliance check: python -m scripts.compliance_check. Kuch badalta nahi."""
import sqlite3
from pathlib import Path

from app.core.config import BASE_DIR
from app.services.compliance import check_compliance, setting


def main() -> None:
    db_path = setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db")
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM videos WHERE status NOT IN ('failed', 'rejected') ORDER BY id").fetchall()
    con.close()
    for r in rows:
        rep = check_compliance(db_path, r)
        print(f"#{r['id']} [{r['status']}] {'OK' if rep['ok'] else 'BLOCK'}")
        for m in rep["blocking"]:
            print("   BLOCK:", m)
        for m in rep["warnings"]:
            print("   warn :", m)


if __name__ == "__main__":
    main()
