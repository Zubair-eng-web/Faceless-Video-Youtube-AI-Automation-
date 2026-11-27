"""Dashboard: Shayari Studio page (sidebar). Naya video, meri videos, checklist aur madad."""
import json
from pathlib import Path

import streamlit as st

try:
    from dashboard.shayari_panel import enabled, render_shayari
except ImportError:  # pragma: no cover
    from shayari_panel import enabled, render_shayari

NO_PLAYER = {"queued", "generating", "failed"}
REVIEWABLE = {"ready", "needs_review"}


def is_shayari(video) -> bool:
    run_dir = video.get("run_dir")
    return bool(run_dir) and (Path(run_dir) / "shayari_poem.json").is_file()


def shayari_videos(videos) -> list:
    return [v for v in videos if is_shayari(v)]


def video_label(v) -> str:
    title = (v.get("title") or v.get("topic") or "Untitled")[:40]
    return "#%s | %s | %s" % (v["id"], v.get("status"), title)


def _read(run_dir, name):
    try:
        return json.loads((Path(run_dir) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def _tab_videos(client, vids) -> None:
    if not vids:
        st.info("Abhi koi Shayari video nahi. 'Naya Video' tab se banayein.")
        return
    counts = {}
    for v in vids:
        counts[v["status"]] = counts.get(v["status"], 0) + 1
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total", len(vids))
    k2.metric("Ready", counts.get("ready", 0) + counts.get("approved", 0))
    k3.metric("Review chahiye", counts.get("needs_review", 0))
    k4.metric("Failed", counts.get("failed", 0))
    by_label = {video_label(v): v for v in vids}
    v = by_label[st.selectbox("Video chunein", list(by_label), key="shp_pick")]
    left, right = st.columns([3, 2])
    with left:
        if v["status"] not in NO_PLAYER:
            st.video(client.video_url(v["id"]))
        else:
            st.caption("Video abhi tayyar nahi (status: %s)" % v["status"])
        if v.get("error"):
            st.error(v["error"])
    with right:
        if v["status"] not in NO_PLAYER:
            try:
                st.image(client.thumbnail_bytes(v["id"]), use_container_width=True)
            except Exception:
                st.caption("Thumbnail nahi")
        analysis = _read(v["run_dir"], "shayari_analysis.json") or {}
        poem = _read(v["run_dir"], "shayari_poem.json") or {}
        st.markdown("**Zaban:** %s  \n**Emotion:** %s  \n**Units:** %s" % (
            poem.get("language", "-"), analysis.get("overall_emotion", "-"), len(poem.get("units", []))))
        if analysis.get("theme"):
            st.caption("Theme: " + analysis["theme"])
    sim = _read(v["run_dir"], "shayari_similarity.json")
    if sim:
        for b in sim.get("blocking", []):
            st.error("Similarity: " + b)
        for w in sim.get("warnings", []):
            st.warning("Similarity: " + w)
    if v["status"] in REVIEWABLE:
        st.caption("Approve se pehle video poori dekhein aur Checklist tab mein ticks lagayein.")
        if st.button("Approve karein", key="shp_approve_%s" % v["id"], type="primary"):
            try:
                client.approve(v["id"])
                st.success("Approve ho gayi. Videos page se publish ya schedule karein.")
            except Exception as exc:
                st.error(str(exc))


def _tab_checklist(client, vids) -> None:
    if not vids:
        st.info("Checklist ke liye pehle koi video banayein.")
        return
    by_label = {video_label(v): v for v in vids}
    v = by_label[st.selectbox("Video chunein", list(by_label), key="shp_cl_pick")]
    try:
        rep = client._request("GET", "/shayari/%d/checklist" % v["id"]).json()
    except Exception as exc:
        st.error(str(exc))
        return
    manual = rep["manual"]
    done = sum(1 for m in manual if m["done"])
    st.progress(done / len(manual), text="Manual ticks: %d/%d" % (done, len(manual)))
    st.markdown("##### Aap ko khud check karna hai")
    for m in manual:
        now = st.checkbox(m["label"], value=m["done"], key="shp_t_%d_%s" % (v["id"], m["key"]))
        if now != m["done"]:
            try:
                client._request("POST", "/shayari/%d/checklist/%s" % (v["id"], m["key"]), json={"done": now})
            except Exception as exc:
                st.error(str(exc))
                return
            st.rerun()
    auto_block = [b for b in rep["blocking"] if not b.startswith("manual tick")]
    if auto_block or rep["warnings"]:
        st.markdown("##### Khud ki jaanch ke nateeje")
    for b in auto_block:
        st.error(b)
    for w in rep["warnings"]:
        st.warning(w)
    if rep["ok"]:
        st.success("Checklist poori hai. Video publish ke liye tayyar hai.")
    else:
        st.info("Abhi publish nahi ho sakti, upar ke masle ya baqi ticks poore karein.")


def _tab_help() -> None:
    st.markdown(
        "**Kaam kaise hota hai**\n\n"
        "1. Shayari paste karein, zaban aur rights chunein (rights ke baghair video nahi banti).\n"
        "2. 'Check karein' se zaban, waqt aur rights ki jaanch dekhein.\n"
        "3. 'Video banayen' dabayen. Awaaz, music, visuals aur captions khud bante hain.\n"
        "4. 'Meri Videos' mein video dekhein, phir 'Checklist' mein ticks lagayein.\n"
        "5. Approve karein, phir Videos page se publish ya schedule karein.\n\n"
        "**Yaad rakhein**\n\n"
        "- Sirf apni, public domain ya ijazat wali shayari use karein.\n"
        "- Awaaz AI se banti hai (Edge TTS), monetization se pehle uske terms check karein.\n"
        "- Music har video ka apna original generate hota hai.\n"
        "- Similarity jaanch monetization ki guarantee nahi.\n"
        "- Sindhi ki awaaz abhi khud nahi banti (Task 97).")


def render(client) -> None:
    st.header("Shayari Studio")
    st.caption("Urdu, Sindhi ya English shayari se Short video: awaaz, original music, visuals aur captions.")
    if not enabled():
        st.warning("Shayari Studio abhi band hai.")
        st.code("SHAYARI_ENABLED=true", language="text")
        st.caption(".env file mein ye line likhein, phir API aur dashboard dobara chalayein.")
        return
    try:
        channels = client.channels()
        vids = shayari_videos(client.videos(limit=200))
    except Exception as exc:
        st.error(str(exc))
        return
    t_new, t_vids, t_check, t_help, t_draft = st.tabs(["Naya Video", "Meri Videos", "Checklist", "Madad", "AI Draft"])
    with t_draft:
        _draft_tab()
    with t_new:
        render_shayari(client, channels)
    with t_vids:
        _tab_videos(client, vids)
    with t_check:
        _tab_checklist(client, vids)
    with t_help:
        _tab_help()


def _draft_tab():
    try:
        from dashboard.shayari_draft_panel import render_draft_tab
    except ImportError:
        from shayari_draft_panel import render_draft_tab
    render_draft_tab()
