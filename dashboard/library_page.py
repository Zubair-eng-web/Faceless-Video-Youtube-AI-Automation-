"""Content Library: saari videos, search aur filter, thumbnail ke saath."""
import streamlit as st

try:
    from dashboard.ui import badge_html
except ImportError:
    from ui import badge_html


def _videos_tab(client):
    st.subheader("Content Library")
    q = st.text_input("Search (title ya topic)", key="lib_q").strip().lower()
    videos = client.videos(limit=200)
    if q:
        videos = [v for v in videos if q in f"{v.get('title') or ''} {v.get('topic') or ''}".lower()]
    st.caption(f"{len(videos)} items")
    if not videos:
        st.info("Koi item nahi mila.")
        return
    for v in videos:
        with st.container(border=True):
            a, b = st.columns([1, 4])
            try:
                if v.get("status") != "failed":
                    a.image(client.thumbnail_bytes(v["id"]))
            except Exception:
                a.caption("Thumbnail nahi")
            b.markdown(f"**{v.get('title') or v.get('topic') or 'Untitled'}**")
            b.markdown(badge_html(v["status"]), unsafe_allow_html=True)
            seo = v.get("seo") or {}
            if seo.get("tags"):
                b.caption("Tags: " + ", ".join(seo["tags"][:8]))
            b.caption(f"#{v['id']} | {v.get('language', '')} | {(v.get('created_at') or '')[:16]}")


def _asset_paths():
    out, music, db = "output", "assets/music", "data/app.db"
    try:
        from app.core import config as _c
        cfg = getattr(_c, "settings", _c)
        for attr, cur in (("output_dir", "out"), ("music_dir", "music"), ("db_path", "db")):
            val = getattr(cfg, attr, None) or getattr(cfg, attr.upper(), None)
            if val:
                if cur == "out":
                    out = str(val)
                elif cur == "music":
                    music = str(val)
                else:
                    db = str(val)
    except Exception:
        pass
    return out, music, db


@st.cache_data(ttl=60, show_spinner=False)
def _load_index(out, music, db):
    from app.services import asset_index as ai
    return ai.build_index(out, music, db)


def _assets_tab():
    from pathlib import Path
    from app.services import asset_index as ai

    out, music, db = _asset_paths()
    if st.button("Dobara scan karein", key="as_rescan"):
        _load_index.clear()
    items = _load_index(out, music, db)
    use = ai.storage_usage(items)
    m1, m2, m3 = st.columns(3)
    m1.metric("Kul assets", use["count"])
    m2.metric("Storage", use["human"])
    m3.metric("Bina license", use["unlicensed"])
    st.caption("Bina license = license maloom nahi ya UNVERIFIED. Publish se pehle check karein.")

    c1, c2, c3 = st.columns(3)
    q = c1.text_input("Search", key="as_q")
    kind = c2.selectbox("Qism", ["Sab", "video", "image", "audio", "other"], key="as_kind")
    source = c3.selectbox("Source", ["Sab", "library", "run", "music"], key="as_source")
    lic = st.radio("License", ["Sab", "License wali", "Bina license"], horizontal=True, key="as_lic")
    found = ai.search(items, q, None if kind == "Sab" else kind, None if source == "Sab" else source,
                      {"Sab": None, "License wali": True, "Bina license": False}[lic], limit=50)
    st.caption("%d mile (max 50 dikhte hain)" % len(found))
    if not found:
        st.info("Koi asset nahi mila.")
        return
    idx = st.selectbox("Preview", list(range(len(found))), key="as_pick",
                       format_func=lambda i: "[%s/%s] %s (%s)" % (found[i]["source"], found[i]["kind"],
                                                                 found[i]["name"], ai.human_size(found[i]["size"])))
    it = found[idx]
    st.caption("License: %s" % it["license"])
    st.caption(it["path"])
    f = Path(it["path"])
    if not f.is_file():
        st.warning("File disk par nahi mili.")
    elif it["kind"] == "image":
        st.image(str(f), width=360)
    elif it["kind"] == "audio":
        st.audio(str(f))
    elif it["kind"] == "video":
        if st.checkbox("Video preview (bhari ho sakti hai)", key="as_vid"):
            st.video(str(f))


def page_library(client):
    st.subheader("Content Library")
    t1, t2 = st.tabs(["Videos", "Assets"])
    with t1:
        _videos_tab(client)
    with t2:
        _assets_tab()
