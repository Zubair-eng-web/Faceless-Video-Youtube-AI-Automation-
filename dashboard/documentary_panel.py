"""Documentary Studio panel (Task 108): template chunein, topic likhein, documentary banayen."""
import streamlit as st

try:
    from dashboard.api_client import ApiError
except ImportError:
    from api_client import ApiError

LANGS = ["English", "Urdu", "Hindi", "Arabic", "Spanish", "French"]
FALLBACK = [
    {"key": "history", "label": "History", "description": ""},
    {"key": "science", "label": "Science", "description": ""},
    {"key": "tech", "label": "Technology", "description": ""},
    {"key": "biography", "label": "Biography", "description": ""},
]


def template_options(templates) -> dict:
    return {t["label"]: t for t in (templates or FALLBACK)}


def render_documentary(client, channels=None) -> None:
    st.subheader("Documentary Studio")
    st.caption("Topic se poori documentary: research, chapters, narration, sources aur video. "
               "Long-form pipeline use hoti hai (fact-check ke saath). Approve se pehle khud dekhein.")
    try:
        templates = client._request("GET", "/documentary/templates").json()
    except Exception:  # noqa: BLE001
        templates = FALLBACK
    opts = template_options(templates)
    label = st.selectbox("Template", list(opts), key="doc_tpl")
    if opts[label].get("description"):
        st.caption(opts[label]["description"])
    topic = st.text_input("Topic", key="doc_topic", placeholder="jaise: The fall of the Roman Empire")
    c1, c2, c3 = st.columns(3)
    language = c1.selectbox("Language", LANGS, key="doc_lang")
    minutes = c2.slider("Minutes", 3, 20, 8, key="doc_min")
    chans = {"(koi channel nahi)": None, **{c["name"]: c["id"] for c in (channels or [])}}
    channel = c3.selectbox("Channel", list(chans), key="doc_ch")
    ok = len(topic.strip()) >= 3
    if st.button("Documentary banayen", type="primary", disabled=not ok, key="doc_go"):
        try:
            job = client._request("POST", "/documentary/generate", json={
                "topic": topic.strip(), "template": opts[label]["key"], "language": language,
                "minutes": float(minutes), "channel_id": chans[channel]}).json()
            st.success(f"Job #{job['id']} shuru ho gaya. Videos page par progress dekhein.")
        except ApiError as exc:
            st.error(str(exc))
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))

    with st.expander("Sources dekhein (video id se)"):
        vid = st.number_input("Video id", min_value=1, step=1, key="doc_vid")
        if st.button("Sources dikhayen", key="doc_src"):
            try:
                d = client._request("GET", f"/videos/{int(vid)}/documentary").json()["sources"]
                if not d.get("available"):
                    st.info("Is video ki research file nahi mili.")
                for x in d.get("links", []):
                    st.write(f"- {x}")
                if d.get("publishers"):
                    st.caption("Publishers: " + ", ".join(d["publishers"]))
                for w in d.get("warnings", []):
                    st.warning(w)
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))