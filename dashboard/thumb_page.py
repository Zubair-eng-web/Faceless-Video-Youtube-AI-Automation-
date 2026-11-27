"""Thumbnail Studio: maujooda thumbnails dekhna aur download karna."""
import streamlit as st


def page_thumbnails(client):
    st.subheader("Thumbnail Studio")
    videos = [v for v in client.videos(limit=100) if v["status"] != "failed"]
    if not videos:
        st.info("Abhi koi thumbnail nahi.")
        return
    cols = st.columns(3)
    for i, v in enumerate(videos):
        with cols[i % 3]:
            try:
                data = client.thumbnail_bytes(v["id"])
            except Exception:
                continue
            st.image(data)
            st.caption(f"#{v['id']} {v.get('title') or v.get('topic') or ''}"[:70])
            seo = v.get("seo") or {}
            if seo.get("thumbnail_text"):
                st.caption("Text: " + seo["thumbnail_text"])
            st.download_button("Download", data, file_name=f"thumbnail_{v['id']}.jpg", mime="image/jpeg", key=f"dl_{v['id']}")
