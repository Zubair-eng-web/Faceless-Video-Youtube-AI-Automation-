"""AI Voiceover: video ki script (storyboard) aur narration padhna."""
import streamlit as st


def _page_narration(client):
    st.subheader("AI Voiceover")
    videos = [v for v in client.videos(limit=100) if v["status"] != "failed"]
    if not videos:
        st.info("Abhi koi video nahi.")
        return
    pick = st.selectbox("Video", [v["id"] for v in videos],
                        format_func=lambda i: next((v.get("title") or v.get("topic") or str(i)) for v in videos if v["id"] == i))
    try:
        sb = client.storyboard(pick)
    except Exception as exc:
        st.warning(f"Script nahi mili: {exc}")
        return
    scenes = sb.get("scenes", []) if isinstance(sb, dict) else []
    st.caption(f"{len(scenes)} scenes | voice: {sb.get('voice', '-') if isinstance(sb, dict) else '-'}")
    for s in scenes:
        with st.container(border=True):
            st.markdown(f"**Scene {s.get('number', '')}**")
            st.write(s.get("narration", ""))
    text = "\n\n".join(s.get("narration", "") for s in scenes)
    if text:
        st.download_button("Narration download", text, file_name=f"narration_{pick}.txt", key="nar_dl")


def page_voiceover(client):
    """AI Voiceover: Narration aur Voice Library (Task 106)."""
    tab_narration, tab_library = st.tabs(["Narration", "Voice Library"])
    with tab_narration:
        _page_narration(client)
    with tab_library:
        try:
            from dashboard.voice_library_panel import voice_library_panel
        except ImportError:
            from voice_library_panel import voice_library_panel
        voice_library_panel()
