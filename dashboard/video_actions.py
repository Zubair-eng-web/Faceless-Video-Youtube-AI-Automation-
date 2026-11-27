"""Dashboard: video par Download aur Delete."""
import streamlit as st

NO_FILE = {"queued", "generating", "failed"}
BUSY = {"queued", "generating", "publishing"}
LIVE = {"published", "scheduled"}


def video_actions(client, video, key="act", state_key="vid_pick"):
    vid, status = video["id"], video["status"]
    st.markdown("---")
    c1, c2 = st.columns(2)
    with c1:
        if status in NO_FILE:
            st.caption("Download: is status mein video file nahi hoti")
        else:
            st.link_button("Download video (mp4)", client.download_url(vid), use_container_width=True)
    with c2:
        if status in BUSY:
            st.caption("Ban rahi ya upload ho rahi video abhi delete nahi ho sakti")
            return
        sure = st.checkbox("Pakka delete karna hai", key=f"{key}_ok_{vid}")
        if status in LIVE:
            st.caption("YouTube par video rahegi, sirf yahan se hategi")
        if st.button("Delete video", key=f"{key}_del_{vid}", disabled=not sure):
            try:
                client.delete_video(vid, force=status in LIVE)
            except Exception as exc:
                st.error(str(exc))
                return
            st.session_state.pop(state_key, None)
            st.rerun()
