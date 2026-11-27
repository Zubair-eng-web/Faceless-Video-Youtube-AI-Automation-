"""Dashboard: Videos page. Cards par Open/Delete; Open par sirf us video ka alag page."""
import streamlit as st

try:
    from dashboard.ui import badge_html
except ImportError:  # pragma: no cover
    from ui import badge_html

OPEN_KEY = "vid_open"
FLASH_KEY = "vid_flash"
NO_THUMB = {"queued", "generating", "failed"}
BUSY = {"queued", "generating", "publishing"}
LIVE = {"published", "scheduled"}
NCOLS = 4


def kind_of(v) -> str:
    return "Short" if (v.get("duration") or 0) <= 90 else "Long"


def can_delete(status) -> bool:
    return status not in BUSY


def remove_video(client, v):
    """Delete chalata hai. Galti ho to uska text wapas, warna None."""
    try:
        client.delete_video(v["id"], force=v.get("status") in LIVE)
    except Exception as exc:
        return str(exc) or "Delete nahi ho saka"
    return None


def _open(vid) -> None:
    st.session_state[OPEN_KEY] = vid


def _close() -> None:
    st.session_state.pop(OPEN_KEY, None)


def delete_control(client, v, key) -> None:
    vid, status = v["id"], v.get("status")
    if not can_delete(status):
        st.button("Delete", key=f"{key}_dx_{vid}", disabled=True, use_container_width=True,
                  help="Ban rahi ya upload ho rahi video abhi delete nahi ho sakti")
        return
    holder = st.popover("Delete", use_container_width=True) if hasattr(st, "popover") else st.expander("Delete")
    with holder:
        st.write(f"Video #{vid} pakki delete karni hai?")
        if status in LIVE:
            st.caption("YouTube par video rahegi, sirf yahan se hategi")
        if st.button("Haan, delete karo", key=f"{key}_dy_{vid}", type="primary"):
            err = remove_video(client, v)
            if err:
                st.error(err)
                return
            st.session_state[FLASH_KEY] = f"Video #{vid} delete ho gayi"
            if st.session_state.get(OPEN_KEY) == vid:
                _close()
            st.rerun()


def _thumb(client, v) -> None:
    if v.get("status") in NO_THUMB:
        st.caption("Thumbnail abhi nahi")
        return
    try:
        st.image(client.thumbnail_bytes(v["id"]), use_container_width=True)
    except Exception:
        st.caption("Thumbnail nahi")


def grid_page(client, d) -> None:
    st.subheader("Videos")
    channels = client.channels()
    names = {c["id"]: c["name"] for c in channels}
    options = d["channel_options"](channels)
    all_ = d["ALL"]
    c1, c2, c3 = st.columns([2, 2, 1])
    status = c1.selectbox("Status", [all_] + list(d["STATUSES"]))
    label = c2.selectbox("Channel", [all_] + list(options))
    c3.write("")
    if c3.button("Refresh"):
        st.rerun()
    videos = client.videos(status=None if status == all_ else status,
                           channel_id=None if label == all_ else options[label])
    d["live_progress"](client)
    if not videos:
        st.info("Abhi koi video nahi. 'Create Video' page se banayen.")
        return
    counts = {}
    for v in videos:
        counts[v["status"]] = counts.get(v["status"], 0) + 1
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Is list mein", len(videos))
    k2.metric("Ready", counts.get("ready", 0) + counts.get("approved", 0))
    k3.metric("Published", counts.get("published", 0))
    k4.metric("Failed", counts.get("failed", 0) + counts.get("publish_failed", 0))
    st.markdown("<style>div[data-testid='stImage'] img{max-height:120px;object-fit:cover;border-radius:8px}</style>",
                unsafe_allow_html=True)
    per = st.radio("Per page", [12, 24, 48], horizontal=True, key="vid_per")
    pages = max(1, -(-len(videos) // per))
    pg = int(st.number_input("Page", 1, pages, 1, key="vid_pg")) if pages > 1 else 1
    shown = videos[(pg - 1) * per:pg * per]
    st.caption(f"{len(videos)} videos | page {pg}/{pages}")
    for start in range(0, len(shown), NCOLS):
        cols = st.columns(NCOLS)
        for col, v in zip(cols, shown[start:start + NCOLS]):
            with col.container(border=True):
                _thumb(client, v)
                mins = (v.get("duration") or 0) / 60
                st.markdown(f"**{(v.get('title') or v.get('topic') or 'Untitled')[:48]}**")
                st.markdown(badge_html(v["status"]) + f" &nbsp;<small>{kind_of(v)} | {mins:.1f} min</small>",
                            unsafe_allow_html=True)
                st.button("Open", key=f"open_{v['id']}", use_container_width=True,
                          on_click=_open, args=(v["id"],))
                delete_control(client, v, "card")
    with st.expander("Table view"):
        st.dataframe(d["video_rows"](videos, names), hide_index=True)


def detail_page(client, d, vid) -> None:
    st.button("\u2190 Back to Videos", key="vid_back", on_click=_close)
    try:
        v = dict(client.video(vid))
    except Exception as exc:
        st.error(str(exc))
        return
    v.setdefault("id", vid)
    status = v.get("status", "")
    mins = (v.get("duration") or 0) / 60
    st.header(v.get("title") or v.get("topic") or f"Video #{vid}")
    st.markdown(badge_html(status) + f" &nbsp;<small>Video #{vid} | {kind_of(v)} | {mins:.1f} min</small>",
                unsafe_allow_html=True)
    d["live_progress"](client)
    d["video_detail"](client, vid)
    try:
        from dashboard.video_actions import video_actions
    except ImportError:  # pragma: no cover
        from video_actions import video_actions
    video_actions(client, v, key="open", state_key=OPEN_KEY)


def render(client, deps) -> None:
    flash = st.session_state.pop(FLASH_KEY, None)
    if flash:
        st.success(flash)
    vid = st.session_state.get(OPEN_KEY)
    if vid is not None:
        detail_page(client, deps, vid)
    else:
        grid_page(client, deps)