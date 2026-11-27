"""Shorts workspace: sirf chhoti videos (duration <= 90s) ki list aur player."""
import streamlit as st

try:
    from dashboard.ui import badge_html
except ImportError:
    from ui import badge_html


def page_shorts(client):
    st.subheader("Shorts")
    shorts = [v for v in client.videos(limit=200) if (v.get("duration") or 0) <= 90]
    c1, c2, c3 = st.columns(3)
    c1.metric("Shorts", len(shorts))
    c2.metric("Published", sum(1 for v in shorts if v["status"] == "published"))
    c3.metric("Ready", sum(1 for v in shorts if v["status"] in ("ready", "approved")))
    if not shorts:
        st.info("Abhi koi Short nahi. Generate page se banayen.")
        return
    pick = st.selectbox("Short chunein", [v["id"] for v in shorts],
                        format_func=lambda i: next((v.get("title") or v.get("topic") or str(i)) for v in shorts if v["id"] == i))
    v = next(x for x in shorts if x["id"] == pick)
    st.markdown(badge_html(v["status"]), unsafe_allow_html=True)
    if v["status"] in ("ready", "needs_review", "approved", "published"):
        st.video(client.video_url(pick))
