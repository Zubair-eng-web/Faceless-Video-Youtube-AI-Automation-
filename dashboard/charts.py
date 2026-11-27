"""Dashboard charts: pure helpers (testable) + Streamlit render."""
from collections import Counter
from datetime import date, datetime, timedelta

import streamlit as st

SHORT_MAX = 90


def _day(value):
    try:
        return datetime.fromisoformat(str(value)[:19]).date()
    except (ValueError, TypeError):
        return None


def daily_counts(videos, days: int, today=None) -> list[tuple[str, int]]:
    today = today or date.today()
    want = [(today - timedelta(days=i)) for i in range(days - 1, -1, -1)]
    seen = Counter(_day(v.get("created_at")) for v in videos)
    return [(d.isoformat(), seen.get(d, 0)) for d in want]


def status_counts(videos) -> dict:
    return dict(Counter(v.get("status", "?") for v in videos))


def kind_counts(videos) -> dict:
    c = Counter("Short" if (v.get("duration") or 0) <= SHORT_MAX else "Long" for v in videos)
    return {"Short": c.get("Short", 0), "Long": c.get("Long", 0)}


def render_charts(videos) -> None:
    import pandas as pd
    st.markdown("##### Content performance")
    if not videos:
        st.info("Charts ke liye abhi data nahi.")
        return
    days = st.radio("Range", [7, 30, 90], horizontal=True, key="chart_days", format_func=lambda d: f"{d} din")
    a, b = st.columns([3, 2])
    d = daily_counts(videos, days)
    a.caption("Roz banayi gayi videos")
    a.bar_chart(pd.DataFrame({"Videos": [n for _, n in d]}, index=[x for x, _ in d]))
    b.caption("Status")
    s = status_counts(videos)
    b.bar_chart(pd.DataFrame({"Videos": list(s.values())}, index=list(s.keys())))
    k = kind_counts(videos)
    st.caption(f"Short: {k['Short']} | Long: {k['Long']}")
