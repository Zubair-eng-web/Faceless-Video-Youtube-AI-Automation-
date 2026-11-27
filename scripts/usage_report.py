"""Usage report: python -m scripts.usage_report. Kuch badalta nahi."""
from pathlib import Path

from app.core.config import BASE_DIR
from app.services.compliance import setting
from app.services.usage import usage_summary


def main() -> None:
    u = usage_summary(setting("DB_PATH", Path(BASE_DIR) / "data" / "app.db"))
    print(f"Gemini aaj: {u['gemini_today']} (limit: {u['gemini_limit'] or 'set nahi'})")
    print(f"Uploads aaj: {u['uploads_today']}/{u['upload_limit']}")
    print(f"YouTube units (andaaza): {u['youtube_units_estimate']}/{u['youtube_units_quota']}")
    for d in u["gemini_days"]:
        print(f"  {d['day']}: {d['requests']}")
    print(u["note"])


if __name__ == "__main__":
    main()