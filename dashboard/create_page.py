"""Dashboard: Create Video. Format, topic, duration aur options ek saaf form mein."""
import streamlit as st

LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"]
KINDS = {"Short (9:16, 15-90 second)": "short", "Long (16:9, 3-20 minute)": "long"}
CUSTOM = "Custom"
SHORT_OPTIONS = {"30 second": 30, "45 second": 45, "1 minute": 60, "1.5 minute": 90}
LONG_MINUTES = [3, 4, 5, 6, 8, 10, 12, 15, 18, 20]


def validate(kind, topic, niche, has_channel=False):
    """Galti ka message wapas deta hai, sab theek ho to None."""
    topic, niche = (topic or "").strip(), (niche or "").strip()
    if kind == "long" and len(topic) < 3:
        return "Long video ke liye topic likhna zaroori hai (kam az kam 3 harf)"
    if kind == "short" and not topic and not niche and not has_channel:
        return "Topic likhein, ya niche likhein, ya niche wala channel chunein"
    return None


def duration_choices(kind):
    if kind == "short":
        return list(SHORT_OPTIONS) + [CUSTOM]
    return [f"{m} minute" for m in LONG_MINUTES] + [CUSTOM]


def resolve_duration(kind, label, custom=None):
    """(seconds, minutes) wapas deta hai. Short seconds use karta hai, Long minutes."""
    if kind == "short":
        secs = int(custom or 40) if label == CUSTOM else SHORT_OPTIONS[label]
        return max(15, min(90, secs)), 10.0
    mins = float(custom or 10) if label == CUSTOM else float(label.split()[0])
    return 40, max(3.0, min(20.0, mins))


def estimate(kind, seconds, minutes):
    if kind == "short":
        return "Banne mein lagbhag 2-4 minute lagenge."
    lo, hi = round(minutes * 1.5), round(minutes * 2.5)
    return f"Banne mein lagbhag {lo}-{hi} minute lagenge (internet aur Gemini ki raftaar par depend)."


def pretty(kind, seconds, minutes):
    if kind == "short":
        return f"{seconds} second" if seconds < 60 else f"{seconds / 60:g} minute"
    return f"{minutes:g} minute"


def submit(client, kind, topic, channel_id, language, seconds, minutes, niche=""):
    """Short ya Long ka sahi API call. Job ka dict wapas deta hai."""
    topic = (topic or "").strip()
    if kind == "long":
        r = client._request("POST", "/long/generate", json={
            "topic": topic, "language": language, "minutes": minutes,
            "channel_id": channel_id, "series_id": None})
        return r.json()
    return client.generate(topic=topic or None, channel_id=channel_id, niche=(niche or "").strip() or None,
                           language=language, seconds=seconds)


def page_create(client):
    st.header("Create Video")
    st.caption("Format, topic aur duration chunein. Script, awaaz, clips, captions, thumbnail aur SEO khud hota hai.")
    channels = client.channels()
    by_name = {c["name"]: c for c in channels}
    opts = {"(koi channel nahi)": None, **{c["name"]: c["id"] for c in channels}}

    with st.container(border=True):
        st.markdown("##### 1. Video ka format")
        kind_label = st.radio("Format", list(KINDS), horizontal=True, label_visibility="collapsed", key="cv_kind")
        kind = KINDS[kind_label]
        st.caption("Short: vertical, YouTube Shorts ke liye. Long: horizontal, educational ya documentary style."
                   if kind == "short" else
                   "Long: horizontal 1920x1080, chapters ke saath. Pehli baar 5-8 minute try karein.")

    if kind == "long":
        mode = st.radio("Long video ka tareeqa", ["Single topic", "Multi-Topic Builder", "Documentary Studio", "News / Talk Show"], horizontal=True,
                        key="cv_mode")
        if mode == "Multi-Topic Builder":
            try:
                from dashboard.multi_panel import render_multi
            except ImportError:
                from multi_panel import render_multi
            render_multi(client, channels)
            return
        if mode == "Documentary Studio":
            try:
                from dashboard.documentary_panel import render_documentary
            except ImportError:
                from documentary_panel import render_documentary
            render_documentary(client, channels)
            return
        if mode == "News / Talk Show":
            try:
                from dashboard.news_panel import render_news
            except ImportError:
                from news_panel import render_news
            render_news(client, channels)
            return

    with st.container(border=True):
        st.markdown("##### 2. Topic")
        topic = st.text_input("Topic", key="cv_topic", label_visibility="collapsed",
                              placeholder="jaise: Why does the Moon have no atmosphere?")
        st.caption("Saaf aur specific likhein: 'Space' ke bajaye 'Why Mars looks red'. "
                   + ("Short mein topic khali chhor sakte hain, AI niche se khud chunega." if kind == "short"
                      else "Long video ke liye topic zaroori hai."))

    with st.container(border=True):
        st.markdown("##### 3. Duration")
        label = st.selectbox("Video kitni lambi ho?", duration_choices(kind), index=2 if kind == "short" else 5,
                             key=f"cv_dur_{kind}")
        custom = None
        if label == CUSTOM:
            if kind == "short":
                custom = st.slider("Seconds", 15, 90, 40, key="cv_cs")
            else:
                custom = st.number_input("Minutes", 3.0, 20.0, 10.0, 0.5, key="cv_cm")
        seconds, minutes = resolve_duration(kind, label, custom)
        st.caption(estimate(kind, seconds, minutes))

    with st.container(border=True):
        st.markdown("##### 4. Language aur channel")
        a, b = st.columns(2)
        language = a.selectbox("Language", LANGS, key="cv_lang")
        channel = b.selectbox("Channel", list(opts), key="cv_ch")
        ch = by_name.get(channel)
        if ch:
            st.caption(f"Niche: {ch.get('niche') or '-'} | Channel ki voice aur branding lagegi.")
        niche = ""
        if kind == "short" and not topic.strip() and opts[channel] is None:
            niche = st.text_input("Niche (topic khali ho aur channel na ho to)", key="cv_niche")

    err = validate(kind, topic, niche, opts[channel] is not None)
    with st.container(border=True):
        st.markdown("##### Summary")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Format", "Short" if kind == "short" else "Long")
        m2.metric("Duration", pretty(kind, seconds, minutes))
        m3.metric("Language", language)
        m4.metric("Channel", channel if len(channel) <= 14 else channel[:13] + "…")
        if st.button("Video banayen", type="primary", disabled=err is not None, key="cv_go",
                     use_container_width=True):
            try:
                job = submit(client, kind, topic, opts[channel], language, seconds, minutes, niche)
                st.success(f"Video #{job['id']} queue mein hai. Videos page par progress dekhein.")
            except Exception as exc:
                st.error(str(exc))
        elif err and (topic or niche):
            st.info(err)
        st.caption("Banne ke baad video 'ready' hogi. Approve karne se pehle khud dekhein, phir publish.")