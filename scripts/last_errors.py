"""Aakhri failed videos ka poora error (kuch nahi badalta). Usage: python -m scripts.last_errors"""
import sqlite3

from app.core.config import settings

con = sqlite3.connect(str(settings.db_path))
rows = con.execute("select id, created_at, language, error from videos where status='failed' "
                   "order by id desc limit 3").fetchall()
for vid, at, lang, err in rows:
    print("#%s | %s | %s" % (vid, at, lang))
    print((err or "-")[:700])
    print()
if not rows:
    print("Koi failed video nahi")