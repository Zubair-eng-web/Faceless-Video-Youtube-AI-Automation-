"""Create Video page: Multi-Topic Builder panel (sirf Long video ke liye)."""
import streamlit as st

from app.services import multitopic as mt
from app.services import multitopic_state as ms

LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"]
S = "mt_"


# ---------- Pure helpers (tests mein) ----------
def lines_to_points(text):
    return [" ".join(l.split()) for l in str(text or "").splitlines() if l.split()]


def points_to_lines(points):
    return "\n".join(points or [])


def ensure_durations(topics, minutes, durations):
    """Maujooda durations sahi hon to wahi, warna barabar baant kar. Jod hamesha total ke barabar."""
    if not topics:
        return []
    total = int(minutes) * 60
    if durations and len(durations) == len(topics) and sum(durations) == total:
        return [int(d) for d in durations]
    return mt.allocate(total, [1] * len(topics))


def make_plan(main, topics, minutes, durations):
    return {"main_topic": " ".join(str(main).split()), "minutes": int(minutes),
            "topics": [{"title": t, "seconds": int(s), "words": mt.words_for(s)}
                       for t, s in zip(topics, durations)]}


def problem(main, topics, minutes, durations):
    """Outline banane se pehle galti ka message, sab theek ho to None."""
    if not " ".join(str(main or "").split()):
        return "Main topic likhein"
    if not topics:
        return "Kam az kam 1 subtopic chahiye"
    if len(mt.clean_topics(topics)) != len(topics):
        return "Koi topic khali ya dohraya hua hai"
    return mt.validate_plan(list(topics), list(durations), minutes)


def plan_changed(state, topics, durations):
    return ([t["title"] for t in state["topics"]] != list(topics)
            or [t["seconds"] for t in state["topics"]] != [int(d) for d in durations])


def sync_state(state, main, topics, minutes, durations, language):
    """Inputs badal gaye to state ko theek karta hai (approval hat jati hai), ya None agar bilkul purani ho gayi."""
    if not state:
        return None
    if (state["minutes"] != int(minutes) or state["main_topic"] != " ".join(str(main).split())
            or state.get("language") != language):
        return None
    if plan_changed(state, topics, durations):
        try:
            ms.update_plan(state, list(topics), list(durations))
        except ValueError:
            return None
    return state


def apply_outline_edits(state, title, hook, summaries, points_texts):
    """Sirf badli hui cheezein likhta hai. True agar kuch badla."""
    o = state["outline"]
    changed = False
    if " ".join(str(title).split()) != o["title"] or " ".join(str(hook).split()) != o.get("hook", ""):
        ms.edit_outline(state, title=title, hook=hook)
        changed = True
    for i, (s, p) in enumerate(zip(summaries, points_texts)):
        t = state["outline"]["topics"][i]
        pts = lines_to_points(p)
        if " ".join(str(s).split()) != t.get("summary", "") or (pts and pts != t.get("key_points")):
            ms.edit_outline_topic(state, i, summary=s, key_points=pts or None)
            changed = True
    return changed


# ---------- Session callbacks ----------
def _current_topics():
    ss = st.session_state
    ver = ss[S + "ver"]
    return [ss.get(f"{S}t_{ver}_{i}", t) for i, t in enumerate(ss[S + "topics"])]


def _bump():
    st.session_state[S + "ver"] += 1


def _move(i, d):
    ss = st.session_state
    topics = _current_topics()
    dur = ss[S + "dur"]
    ss[S + "topics"] = mt.move_topic(topics, i, d)
    if dur and len(dur) == len(topics):
        ss[S + "dur"] = mt.move_topic(dur, i, d)
    _bump()


def _remove(i):
    ss = st.session_state
    try:
        ss[S + "topics"] = mt.remove_topic(_current_topics(), i)
        ss[S + "dur"] = None
        _bump()
    except (ValueError, IndexError) as exc:
        ss[S + "err"] = str(exc)


def _add():
    ss = st.session_state
    try:
        ss[S + "topics"] = mt.add_topic(_current_topics(), ss.get(S + "new", ""))
        ss[S + "dur"] = None
        ss[S + "new"] = ""
        _bump()
    except ValueError as exc:
        ss[S + "err"] = str(exc)


def _call(client, method, path, **kw):
    kw.setdefault("timeout", 120)
    return client._request(method, path, **kw).json()


# ---------- Progress ----------
def _job_view(client):
    ss = st.session_state
    vid = ss[S + "job"]
    st.markdown(f"##### Multi-Topic video #{vid}")
    try:
        d = _call(client, "GET", f"/videos/{vid}/multi", timeout=20)
    except Exception as exc:
        st.error(str(exc))
        d = None
    if d:
        pr = d.get("progress") or {}
        pct = min(max(int(pr.get("pct", 0)), 0), 100)
        st.progress(pct / 100, text=f"{d['status']} | stage: {pr.get('stage')} | {pr.get('message', '')}")
        if d.get("error"):
            st.error(d["error"])
        for t in d.get("topics", []):
            st.write(("\u2705 " if t["done"] else "\u23f3 ") + f"{t['title']} ({mt.fmt(t['seconds'])})")
        if d["status"] == "failed" and st.button("Failed topic dobara chalayein (baqi dobara nahi banenge)",
                                                 key=S + "resume"):
            try:
                _call(client, "POST", f"/videos/{vid}/multi/resume", timeout=20)
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        if d["status"] in ("ready", "needs_review"):
            st.success("Video tayar hai. Videos page par Open karke dekhein, phir Approve aur Publish.")
    c1, c2 = st.columns(2)
    c1.button("Refresh", key=S + "refresh")
    if c2.button("Nayi multi-topic video", key=S + "newjob"):
        ss[S + "job"] = None
        ss[S + "state"] = None
        st.rerun()


# ---------- Main panel ----------
def render_multi(client, channels):
    ss = st.session_state
    for k, v in (("main", ""), ("topics", []), ("minutes", 10), ("dur", None), ("state", None), ("ver", 0),
                 ("ov", 0), ("job", None), ("err", ""), ("new", ""), ("min_prev", 10)):
        ss.setdefault(S + k, v)
    st.markdown("#### Multi-Topic Video Builder")
    if ss[S + "job"]:
        _job_view(client)
        return
    cols = st.columns(5)
    for col, label in zip(cols, ["One Connected Script", "Continuous Voice", "AI Scenes Per Topic",
                                 "Automatic Transitions", "One Complete Final Video"]):
        col.markdown(f"\u2705 <small>{label}</small>", unsafe_allow_html=True)

    opts = {"(koi channel nahi)": None, **{c["name"]: c["id"] for c in channels}}
    with st.container(border=True):
        st.markdown("##### 1. Duration aur main topic")
        minutes = st.selectbox("Video duration", list(mt.DURATIONS), format_func=lambda m: f"{m} minutes",
                               key=S + "minutes")
        if ss[S + "min_prev"] != minutes:
            ss[S + "min_prev"] = minutes
            ss[S + "dur"] = None
            _bump()
        main = st.text_input("Main topic", key=S + "main", placeholder="jaise: The Story of the Moon")
        a, b = st.columns(2)
        language = a.selectbox("Language", LANGS, key=S + "lang")
        channel = b.selectbox("Channel", list(opts), key=S + "channel")

    with st.container(border=True):
        st.markdown("##### 2. Subtopics (1 se 8)")
        ver = ss[S + "ver"]
        topics = list(ss[S + "topics"])
        edited = []
        for i, t in enumerate(topics):
            c1, c2, c3, c4 = st.columns([8, 1, 1, 1])
            edited.append(c1.text_input(f"Topic {i + 1}", t, key=f"{S}t_{ver}_{i}", label_visibility="collapsed"))
            c2.button("\u2191", key=f"{S}up_{ver}_{i}", on_click=_move, args=(i, -1), disabled=i == 0)
            c3.button("\u2193", key=f"{S}dn_{ver}_{i}", on_click=_move, args=(i, 1), disabled=i == len(topics) - 1)
            c4.button("\u2715", key=f"{S}rm_{ver}_{i}", on_click=_remove, args=(i,),
                      disabled=len(topics) <= mt.MIN_TOPICS)
        ss[S + "topics"] = edited
        if not edited:
            st.info("Abhi koi subtopic nahi. Neeche se add karein ya AI se suggest karwayein.")
        n1, n2 = st.columns([6, 2])
        n1.text_input("Naya topic", key=S + "new", placeholder="naya subtopic likhein",
                      label_visibility="collapsed")
        n2.button("Add Topic", key=S + "add", on_click=_add, disabled=len(edited) >= mt.MAX_TOPICS,
                  use_container_width=True)
        if ss[S + "err"]:
            st.warning(ss[S + "err"])
            ss[S + "err"] = ""
        if st.button("AI se topics suggest karo", key=S + "suggest",
                     disabled=not main.strip() or len(edited) >= mt.MAX_TOPICS):
            try:
                r = _call(client, "POST", "/multi/suggest", json={
                    "main_topic": main, "n": min(5, mt.MAX_TOPICS - len(edited)), "existing": edited,
                    "language": language})
                cur = list(edited)
                for t in r.get("topics", []):
                    try:
                        cur = mt.add_topic(cur, t)
                    except ValueError:
                        pass
                ss[S + "topics"] = cur
                ss[S + "dur"] = None
                _bump()
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    dur = ensure_durations(edited, minutes, ss[S + "dur"])
    ss[S + "dur"] = dur
    with st.container(border=True):
        st.markdown("##### 3. Topic-wise waqt")
        if not edited:
            st.caption("Topics add karne ke baad yahan waqt dikhega.")
        else:
            total = minutes * 60
            st.caption(f"Total: {mt.fmt(sum(dur))} / {mt.fmt(total)} (hamesha barabar rehta hai). "
                       "Ek topic ka waqt badlein, baqi khud adjust honge.")
            hi = max(total - mt.MIN_TOPIC_SECONDS * (len(edited) - 1), dur[0])
            changed = None
            for i, t in enumerate(edited):
                a, b = st.columns([5, 3])
                val = a.number_input(f"{t or 'Topic'} (seconds)", mt.MIN_TOPIC_SECONDS, int(hi), int(dur[i]), 15,
                                     key=f"{S}d_{ss[S + 'ver']}_{i}")
                b.caption(f"{mt.fmt(dur[i])} | ~{mt.words_for(dur[i])} words")
                if int(val) != dur[i] and changed is None:
                    changed = (i, int(val))
            if changed:
                ss[S + "dur"] = mt.adjust(dur, changed[0], changed[1])
                _bump()
                st.rerun()
            if len(edited) > 1 and st.button("AI se waqt baanto (complexity ke hisaab se)", key=S + "smart",
                                             disabled=problem(main, edited, minutes, dur) is not None):
                try:
                    r = _call(client, "POST", "/multi/plan", json={
                        "main_topic": main, "topics": edited, "minutes": minutes, "language": language,
                        "smart": True})
                    ss[S + "dur"] = [t["seconds"] for t in r["topics"]]
                    _bump()
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    err = problem(main, edited, minutes, dur)
    state = sync_state(ss[S + "state"], main, edited, minutes, dur, language)
    if ss[S + "state"] and state is None:
        st.warning("Inputs badal gaye, outline dobara banayein.")
    ss[S + "state"] = state

    with st.container(border=True):
        st.markdown("##### 4. Outline preview aur approval")
        if err and (main or edited):
            st.info(err)
        label = "Outline dobara banayen" if state and state.get("outline") else "Outline banayen"
        if st.button(label, key=S + "outline", type="primary", disabled=err is not None):
            try:
                new = ms.new_state(make_plan(main, edited, minutes, dur), language)
                ss[S + "state"] = _call(client, "POST", "/multi/outline", json={"state": new, "force": True})
                ss[S + "ov"] += 1
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        state = ss[S + "state"]
        if state and state.get("outline"):
            ov = ss[S + "ov"]
            o = state["outline"]
            title = st.text_input("Video title", o["title"], key=f"{S}ot_{ov}")
            hook = st.text_area("Hook (shuru ke 1-2 jumle)", o.get("hook", ""), key=f"{S}oh_{ov}", height=80)
            sums, pts = [], []
            for i, t in enumerate(o["topics"]):
                with st.expander(f"{i + 1}. {t['title']} ({mt.fmt(state['topics'][i]['seconds'])})"):
                    sums.append(st.text_area("Summary", t.get("summary", ""), key=f"{S}os_{ov}_{i}", height=70))
                    pts.append(st.text_area("Key points (har line ek point)", points_to_lines(t.get("key_points")),
                                            key=f"{S}op_{ov}_{i}", height=110))
            b1, b2 = st.columns(2)
            save = b1.button("Edits save karein", key=S + "save", use_container_width=True)
            appr = b2.button("Outline approve karein", key=S + "approve", type="primary",
                             use_container_width=True)
            if save or appr:
                try:
                    apply_outline_edits(state, title, hook, sums, pts)
                    if appr:
                        ms.approve(state)
                    st.rerun()
                except (ValueError, IndexError) as exc:
                    st.error(str(exc))
            if ms.is_approved(state):
                st.success("Outline approved. Ab generation shuru ho sakti hai.")
            else:
                st.info("Generation approve ke baad hi shuru hogi. Koi bhi edit approval hata deta hai.")

    state = ss[S + "state"]
    ready = bool(state) and ms.is_approved(state)
    if st.button("Multi-Topic video banayen", key=S + "start", type="primary", disabled=not ready,
                 use_container_width=True):
        try:
            r = _call(client, "POST", "/multi/start", json={"state": state, "channel_id": opts[channel]}, timeout=30)
            ss[S + "job"] = r["id"]
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
    st.caption("Banne ke baad video 'ready' hogi. Approve aur Publish pehle ki tarah Videos page se hoga.")