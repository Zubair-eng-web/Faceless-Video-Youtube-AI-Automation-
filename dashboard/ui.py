"""Dashboard UI helpers: navigation icons, status badges, KPI cards."""
import streamlit as st

ICONS = {"My Projects": "\U0001F4C1", "Dashboard": "🏠", "Videos": "🎬", "Generate": "✨", "Channels": "📺", "Production": "⚙️",
         "Analytics": "📈", "Variations": "🌐", "Settings": "⚙️", "Long-form": "🎞️", "Shayari Studio": "🪶"}
BADGE = {"ready": "#22c55e", "approved": "#22c55e", "published": "#6366f1", "needs_review": "#f59e0b",
         "queued": "#8b9bb8", "generating": "#38bdf8", "scheduled": "#38bdf8", "publishing": "#38bdf8",
         "failed": "#ef4444", "publish_failed": "#ef4444", "rejected": "#ef4444"}
IN_PRODUCTION = ("queued", "generating", "publishing")


def nav_label(page: str) -> str:
    return f"{ICONS.get(page, '•')}  {page}"


def badge_html(status: str) -> str:
    c = BADGE.get(status, "#8b9bb8")
    return (f"<span style='background:{c}22;color:{c};border:1px solid {c}66;padding:2px 10px;"
            f"border-radius:999px;font-size:.78rem;font-weight:600'>{status}</span>")


def dashboard_numbers(stats: dict, channels: list) -> dict:
    n = lambda k: int(stats.get(k, 0) or 0)
    return {"total": n("total"), "in_production": sum(n(k) for k in IN_PRODUCTION),
            "published": n("published"), "failed": n("failed") + n("publish_failed"), "channels": len(channels)}


def goto(page: str) -> None:
    st.session_state["nav"] = page
