"""Dashboard: My Projects. Drafts, processing, completed, failed; search, filter, rename, duplicate, resume."""
import streamlit as st

from dashboard.api_client import ApiError
from dashboard.theme_light import apply_module_accent, empty_state_html
from dashboard.ui import badge_html, goto

OPEN_KEY = "vid_open"
FLASH = "proj_flash"
TABS = [("all", "All"), ("draft", "Drafts"), ("processing", "Processing"), ("completed", "Completed"), ("failed", "Failed")]
KINDS = ["All", "short", "long", "multi"]


def resume_target(row: dict):
    vid = row["id"]
    if row["status"] == "publish_failed":
        return "POST", f"/videos/{vid}/retry-publish", {}
    if row["kind"] == "multi":
        return "POST", f"/videos/{vid}/multi/resume", {}
    if row["kind"] == "long":
        return "POST", f"/videos/{vid}/long/resume", {}
    return "POST", f"/videos/{vid}/redo", {"json": {"edits": []}}


def can_resume(row: dict) -> bool:
    return row["type"] == "video" and row["status"] in ("failed", "publish_failed")


def can_cancel(row: dict) -> bool:
    return row["type"] == "video" and row["status"] in ("queued", "generating")


def bucket_counts(rows: list) -> dict:
    counts = {key: 0 for key, _ in TABS}
    for r in rows:
        counts["all"] += 1
        counts[r["bucket"]] = counts.get(r["bucket"], 0) + 1
    return counts


def pick_rows(rows: list, bucket: str) -> list:
    return rows if bucket == "all" else [r for r in rows if r["bucket"] == bucket]


def _call(client, method, path, **kw):
    return client._request(method, path, **kw).json()


def _flash(kind: str, text: str) -> None:
    st.session_state[FLASH] = (kind, text)


def _open_video(vid) -> None:
    st.session_state[OPEN_KEY] = vid
    goto("Videos")


def _job_panel(client) -> None:
    with st.expander("System aur jobs"):
        try:
            s = _call(client, "GET", "/jobs/status")
        except ApiError as exc:
            st.caption(f"Job control abhi available nahi: {exc}")
            return
        a, b, c, d = st.columns(4)
        a.metric("Free disk (GB)", s.get("disk_free_gb"))
        b.metric("CPU %", "n/a" if s.get("cpu_percent") is None else s["cpu_percent"])
        c.metric("Memory %", "n/a" if s.get("memory_percent") is None else s["memory_percent"])
        d.metric("AI kaam", "busy" if s.get("busy") else "free")
        for problem in s.get("problems", []):
            st.warning(problem)
        if not s.get("psutil"):
            st.caption("CPU/memory dekhne ke liye: pip install psutil")
        p1, p2 = st.columns(2)
        if p1.button("Temp files ka preview", key="proj_clean_prev"):
            r = _call(client, "POST", "/jobs/cleanup", params={"dry_run": "true"})
            st.info(f"{r['files']} files, {r['dirs']} folders, {r['mb']} MB hatayi ja sakti hain")
        if p2.button("Temp files hatayen", key="proj_clean_do"):
            r = _call(client, "POST", "/jobs/cleanup", params={"dry_run": "false"})
            _flash("success", f"{r['mb']} MB temp files hata di")
            st.rerun()


def _new_draft(client) -> None:
    from app.services.tts import VOICES
    with st.expander("New draft (idea save karein)"):
        with st.form("proj_new_draft", clear_on_submit=True):
            topic = st.text_input("Topic")
            title = st.text_input("Title (optional)")
            kind = st.radio("Type", ["short", "long"], horizontal=True)
            language = st.selectbox("Language", list(VOICES))
            seconds = st.slider("Short: lambai (seconds)", 15, 90, 40)
            minutes = st.slider("Long: lambai (minutes)", 3, 20, 10)
            saved = st.form_submit_button("Draft save karein", type="primary")
        if saved:
            try:
                _call(client, "POST", "/projects/drafts", json={
                    "title": title, "kind": kind, "topic": topic, "language": language,
                    "seconds": int(seconds), "minutes": float(minutes)})
                _flash("success", "Draft save ho gaya")
            except ApiError as exc:
                _flash("error", str(exc))
            st.rerun()


def _row(client, r: dict, pfx: str) -> None:
    ref = r["ref"]
    key = f"{pfx}_{ref}"
    with st.container(border=True):
        left, right = st.columns([5, 4])
        left.markdown(f"**{r['title'][:70]}**")
        meta = f"{r['kind']} | {r['language']}"
        if r.get("duration"):
            meta += f" | {r['duration'] / 60:.1f} min"
        left.markdown(badge_html(r["status"]) + f" &nbsp;<small>{meta}</small>", unsafe_allow_html=True)
        if r.get("error"):
            left.caption(str(r["error"])[:160])
        cols = right.columns(4)
        done = None
        if r["type"] == "video":
            cols[0].button("Open", key=f"{key}_open", use_container_width=True, on_click=_open_video, args=(r["id"],))
            if can_resume(r) and cols[1].button("Resume", key=f"{key}_res", use_container_width=True):
                method, path, kw = resume_target(r)
                done = (lambda: _call(client, method, path, **kw), "Dobara shuru ho gayi")
            elif can_cancel(r) and cols[1].button("Cancel", key=f"{key}_can", use_container_width=True):
                done = (lambda: _call(client, "POST", f"/jobs/{r['id']}/cancel"), "Cancel ki darkhwast bhej di")
        else:
            if cols[0].button("Start", key=f"{key}_go", type="primary", use_container_width=True):
                def start():
                    from dashboard import create_page as cp
                    cp.submit(client, r["kind"], r["topic"], r.get("channel_id"), r["language"],
                              r.get("seconds") or 40, r.get("minutes") or 10.0)
                    _call(client, "DELETE", f"/projects/drafts/{r['id']}")
                done = (start, "Draft se video shuru ho gayi")
            if cols[1].button("Delete", key=f"{key}_del", use_container_width=True):
                done = (lambda: _call(client, "DELETE", f"/projects/drafts/{r['id']}"), "Draft hata diya")
        holder = cols[2].popover("Rename", use_container_width=True) if hasattr(st, "popover") else cols[2].expander("Rename")
        with holder:
            new = st.text_input("Naya naam", r["title"], key=f"{key}_nm")
            if st.button("Save", key=f"{key}_sv"):
                done = (lambda: _call(client, "POST", f"/projects/{ref}/rename", json={"title": new}), "Naam badal diya")
        if cols[3].button("Copy", key=f"{key}_dup", use_container_width=True, help="Duplicate: naya draft"):
            done = (lambda: _call(client, "POST", f"/projects/{ref}/duplicate"), "Duplicate draft ban gaya")
    if done:
        try:
            done[0]()
            _flash("success", done[1])
        except ApiError as exc:
            _flash("error", str(exc))
        st.rerun()


def render(client) -> None:
    apply_module_accent("My Projects")
    st.subheader("My Projects")
    item = st.session_state.pop(FLASH, None)
    if item:
        (st.success if item[0] == "success" else st.error)(item[1])
    _job_panel(client)
    _new_draft(client)
    c1, c2, c3 = st.columns([3, 1, 1])
    q = c1.text_input("Search", key="proj_q", placeholder="title, topic ya language")
    kind = c2.selectbox("Type", KINDS, key="proj_kind")
    c3.write("")
    if c3.button("Refresh", key="proj_refresh"):
        st.rerun()
    params = {}
    if q.strip():
        params["q"] = q.strip()
    if kind != "All":
        params["kind"] = kind
    try:
        rows = _call(client, "GET", "/projects", params=params)
    except ApiError as exc:
        st.error(str(exc))
        return
    counts = bucket_counts(rows)
    tabs = st.tabs([f"{label} ({counts.get(key, 0)})" for key, label in TABS])
    for tab, (key, _label) in zip(tabs, TABS):
        with tab:
            shown = pick_rows(rows, key)
            if not shown:
                st.markdown(empty_state_html("Kuch nahi mila", "Filter badlein ya naya draft banayen"), unsafe_allow_html=True)
            for r in shown[:100]:
                _row(client, r, key)
            if len(shown) > 100:
                st.caption(f"Pehle 100 dikhaye, total {len(shown)}. Search se chhota karein.")