"""Task 107c: News aur Talk Show Studio panel (Create Video page ke liye)."""
import streamlit as st

S = "nw_"
FORMATS = {"News bulletin": "news", "Talk show": "talk_show"}
MODES = {"Fictional (sab kuch farzi)": "fictional", "Factual (apne sources se)": "factual"}
LANGS = ["English", "Urdu", "Hindi"]


# ---------- Pure helpers (tests mein) ----------
def lines_to_text(lines):
    return "\n".join("%s: %s" % (l["speaker"], l["text"]) for l in lines or [])


def parse_lines(text, ids):
    out = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        if not raw.strip():
            continue
        sid, sep, body = raw.partition(":")
        sid = sid.strip()
        if not sep or not body.strip():
            raise ValueError("line %d: format 'speaker: text' hona chahiye" % n)
        if sid not in ids:
            raise ValueError("line %d: anjaan speaker '%s'" % (n, sid))
        out.append({"speaker": sid, "text": " ".join(body.split()), "source_ids": [], "is_claim": False})
    return out


def merge_lines(old, text, ids):
    """Naye text mein purani lines ka source/claim wahin rakhta hai jahan speaker wahi ho."""
    new = parse_lines(text, ids)
    for i, d in enumerate(new):
        if i < len(old) and old[i]["speaker"] == d["speaker"]:
            d["source_ids"] = list(old[i].get("source_ids", []))
            d["is_claim"] = bool(old[i].get("is_claim", False))
    return new


def parse_sources(text):
    """Blocks '---' se alag. Pehli line title, agli http line url, baqi text."""
    out, block = [], []
    for raw in str(text or "").splitlines() + ["---"]:
        if raw.strip() == "---":
            lines = [l for l in block if l.strip()]
            block = []
            if not lines:
                continue
            title, rest, url = lines[0].strip(), lines[1:], ""
            if rest and rest[0].strip().startswith("http"):
                url, rest = rest[0].strip(), rest[1:]
            out.append({"title": title, "url": url, "text": " ".join(" ".join(rest).split())})
        else:
            block.append(raw)
    return out


def _call(client, method, path, **kw):
    kw.setdefault("timeout", 180)
    return client._request(method, path, **kw).json()


def _job_view(client):
    ss = st.session_state
    vid = ss[S + "job"]
    st.markdown("##### News video #%s" % vid)
    try:
        d = _call(client, "GET", "/videos/%s/news" % vid, timeout=20)
    except Exception as exc:
        st.error(str(exc))
        d = None
    if d:
        pr = d.get("progress") or {}
        pct = min(max(int(pr.get("pct", 0)), 0), 100)
        st.progress(pct / 100, text="%s | stage: %s" % (d["status"], pr.get("stage")))
        if d.get("error"):
            st.error(d["error"])
        if d["status"] == "failed" and st.button("Dobara chalayein", key=S + "resume"):
            try:
                _call(client, "POST", "/videos/%s/news/resume" % vid, timeout=20)
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        if d["status"] in ("ready", "needs_review"):
            st.success("Video tayar hai. Videos page par Open karke dekhein, phir Approve aur Publish.")
    c1, c2 = st.columns(2)
    c1.button("Refresh", key=S + "refresh")
    if c2.button("Nayi video", key=S + "newjob"):
        ss[S + "job"] = None
        ss[S + "script"] = None
        st.rerun()


def render_news(client, channels):
    ss = st.session_state
    for k, v in (("script", None), ("job", None), ("ver", 0)):
        ss.setdefault(S + k, v)
    st.markdown("#### News aur Talk Show Studio")
    if ss[S + "job"]:
        _job_view(client)
        return
    with st.container(border=True):
        st.markdown("##### 1. Script ki setting")
        topic = st.text_input("Topic", key=S + "topic", placeholder="jaise: A fictional city runs out of coffee")
        a, b, c = st.columns(3)
        fmt = a.radio("Format", list(FORMATS), key=S + "fmt")
        mode = b.radio("Mode", list(MODES), key=S + "mode")
        lang = c.selectbox("Language", LANGS, key=S + "lang")
        d1, d2 = st.columns(2)
        minutes = d1.slider("Minutes", 1, 10, 3, key=S + "min")
        spk = d2.slider("Speakers", 1, 5, 2, key=S + "spk")
        factual = MODES[mode] == "factual"
        sources, ack = [], False
        if factual:
            st.caption("Har source: pehli line title, doosri line URL (optional), phir text. Sources ke beech '---'. "
                       "Gemini sirf yahi text use karta hai.")
            sources = parse_sources(st.text_area("Sources", key=S + "src", height=160))
        else:
            ack = st.checkbox("Main tasdeeq karta hoon: sab log, idaare aur waqiaat farzi hain, koi asli shakhs nahi.",
                              key=S + "ack")
        ready = bool(topic.strip()) and (bool(sources) if factual else ack)
        if st.button("Script banayen", key=S + "gen", type="primary", disabled=not ready):
            try:
                ss[S + "script"] = _call(client, "POST", "/news/script", json={
                    "topic": topic, "format": FORMATS[fmt], "mode": MODES[mode], "language": lang,
                    "minutes": minutes, "speakers": spk, "sources": sources, "fictional_ack": ack})
                ss[S + "ver"] += 1
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    data = ss[S + "script"]
    if not data:
        return
    script, ver = data["script"], ss[S + "ver"]
    ids = [s["id"] for s in script["speakers"]]
    with st.container(border=True):
        st.markdown("##### 2. Script review aur approval")
        st.caption("Speakers: " + ", ".join("%s = %s (%s)" % (s["id"], s["name"], s["voice"]) for s in script["speakers"]))
        if data.get("errors"):
            st.warning("; ".join(data["errors"]))
        title = st.text_input("Title", script["title"], key="%st_%d" % (S, ver))
        ticker = st.text_area("Ticker (har line ek headline)", "\n".join(script.get("ticker", [])),
                              key="%stk_%d" % (S, ver), height=90)
        text = st.text_area("Lines (format: speaker: text)", lines_to_text(script["lines"]),
                            key="%sl_%d" % (S, ver), height=300)
        approved = st.checkbox("Maine script review kar li, video banayen.", key="%sap_%d" % (S, ver))
        opts = {"(koi channel nahi)": None, **{ch["name"]: ch["id"] for ch in channels}}
        channel = st.selectbox("Channel", list(opts), key=S + "channel")
        if st.button("Video banayen", key=S + "start", type="primary", disabled=not approved):
            try:
                script["title"] = title
                script["ticker"] = [t.strip() for t in ticker.splitlines() if t.strip()]
                script["lines"] = merge_lines(script["lines"], text, ids)
                r = _call(client, "POST", "/news/start", json={"script": script, "channel_id": opts[channel],
                                                               "approved": True}, timeout=30)
                ss[S + "job"] = r["id"]
                st.rerun()
            except Exception as exc:
                st.error(str(exc))