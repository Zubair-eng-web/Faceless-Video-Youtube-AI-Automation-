"""Dashboard page: stats, API status, recent videos, quick actions."""
import streamlit as st

try:
    from dashboard.ui import badge_html, dashboard_numbers, goto
except ImportError:
    from ui import badge_html, dashboard_numbers, goto


def _api_status(client) -> str:
    try:
        s = client.gemini_status()
    except Exception as exc:
        return f"Connection Error ({type(exc).__name__})"
    if isinstance(s, dict):
        for k in ("message", "status", "state"):
            if s.get(k):
                return str(s[k])
        if "connected" in s:
            return "Connected" if s["connected"] else "Not connected"
    return str(s)[:60]


def page_home(client) -> None:
    stats, channels = client.stats(), client.channels()
    n = dashboard_numbers(stats, channels)
    st.subheader("Dashboard")
    cols = st.columns(5)
    for col, (label, key) in zip(cols, (("Total videos", "total"), ("In production", "in_production"),
                                        ("Published", "published"), ("Failed", "failed"), ("Channels", "channels"))):
        col.metric(label, n[key])
    st.caption(f"Gemini API: {_api_status(client)}")

    try:
        from dashboard.usage_page import usage_section
    except ImportError:
        from usage_page import usage_section
    usage_section(client)

    st.markdown("##### Quick actions")
    a, b, c, d = st.columns(4)
    a.button("✨ Nayi video", on_click=goto, args=("Generate",), use_container_width=True)
    b.button("🎞️ Long-form", on_click=goto, args=("Long-form",), use_container_width=True)
    c.button("🎬 Saari videos", on_click=goto, args=("Videos",), use_container_width=True)
    d.button("📈 Analytics", on_click=goto, args=("Analytics",), use_container_width=True)

    all_videos = client.videos(limit=200)
    try:
        from dashboard.charts import render_charts
    except ImportError:
        from charts import render_charts
    render_charts(all_videos)
    st.markdown("##### Recent videos")
    videos = all_videos[:6]
    if not videos:
        st.info("Abhi koi video nahi. Generate se shuru karein.")
        return
    for v in videos:
        with st.container(border=True):
            l, r = st.columns([5, 2])
            l.markdown(f"**{v.get('title') or v.get('topic') or 'Untitled'}**")
            l.caption(f"#{v['id']} | {v.get('language', '')} | {v.get('created_at', '')[:16]}")
            r.markdown(badge_html(v["status"]), unsafe_allow_html=True)
            if v["status"] in ("queued", "generating"):
                r.caption("Production jaari hai")
