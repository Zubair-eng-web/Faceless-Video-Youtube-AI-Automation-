"""Dashboard: Shayari Studio panel (Create Video ke andar, sirf SHAYARI_ENABLED=true par)."""
import streamlit as st

from app.services import compliance

LANG_CHOICES = ["Auto", "Urdu", "Sindhi", "English", "Roman Urdu"]
RIGHTS_LABELS = {"Meri apni (original) shayari": "original", "Public domain": "public_domain",
                 "Licensed": "licensed", "Likhi ijazat": "permission"}


def enabled() -> bool:
    return compliance.env_value("SHAYARI_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")


def build_rights(kind, poet="", confirmed_original=False, death_year=None, source="", license_note="",
                 is_translation=False, translator="") -> dict:
    r = {"type": kind}
    if kind == "original":
        r["confirmed_original"] = bool(confirmed_original)
    if (poet or "").strip():
        r["poet"] = poet.strip()
    if kind == "public_domain":
        if death_year:
            r["death_year"] = int(death_year)
        if (source or "").strip():
            r["source"] = source.strip()
    if kind in ("licensed", "permission") and (license_note or "").strip():
        r["license_note"] = license_note.strip()
    if is_translation:
        r["is_translation"] = True
        if (translator or "").strip():
            r["translator"] = translator.strip()
    return r


def _payload(text, lang, title, rights, channel_id, gender):
    body = {"text": text, "title": title, "rights": rights, "gender": gender}
    if lang != "Auto":
        body["language"] = lang
    if channel_id is not None:
        body["channel_id"] = channel_id
    return body


def render_shayari(client, channels) -> None:
    opts = {"(koi channel nahi)": None, **{c["name"]: c["id"] for c in channels}}
    with st.container(border=True):
        text = st.text_area("Shayari (har misra nayi line mein, sher ke beech khali line)", height=200, key="sh_text")
        a, b, c = st.columns(3)
        lang = a.selectbox("Zaban", LANG_CHOICES, key="sh_lang")
        title = b.text_input("Title (optional)", key="sh_title")
        gender = c.selectbox("Awaaz", ["male", "female"], key="sh_gender")
        channel = st.selectbox("Channel", list(opts), key="sh_channel")
        styles = {"Tarannum (sur se, melody ke saath)": "tarannum", "Seedhi recitation": "spoken"}
        style = styles[st.selectbox("Andaaz", list(styles), key="sh_style")]
    with st.container(border=True):
        st.markdown("##### Rights")
        kind = RIGHTS_LABELS[st.selectbox("Ye shayari kis ki hai?", list(RIGHTS_LABELS), key="sh_rights")]
        poet = st.text_input("Shayar ka naam", key="sh_poet")
        confirmed = death = source = note = ""
        if kind == "original":
            confirmed = st.checkbox("Main tasdeeq karta/karti hoon ke ye meri apni likhi hui hai", key="sh_conf")
        elif kind == "public_domain":
            death = st.number_input("Shayar ke inteqal ka saal", 0, 2100, 0, key="sh_death")
            source = st.text_input("Source/edition", key="sh_source")
        else:
            note = st.text_input("License ya ijazat ka hawala", key="sh_note")
        is_tr = st.checkbox("Ye translation hai", key="sh_tr")
        translator = st.text_input("Translator", key="sh_translator") if is_tr else ""
    rights = build_rights(kind, poet, confirmed, death, source, note, is_tr, translator)
    payload = _payload(text, lang, title, rights, opts[channel], gender)
    payload["style"] = style
    c1, c2 = st.columns(2)
    if c1.button("Check karein", key="sh_check", disabled=not text.strip(), use_container_width=True):
        try:
            info = client._request("POST", "/shayari/analyze", json=payload).json()
            st.write("Zaban: %s | units: %d | andaza: %.0f second" % (
                info["language"], info["units"], info["stats"]["est_seconds"]))
            for w in info["warnings"] + info["rights_check"]["warnings"]:
                st.warning(w)
            for bl in info["rights_check"]["blocking"]:
                st.error(bl)
            if info["rights_check"]["ok"]:
                st.success("Rights theek hain, video bana sakte hain")
        except Exception as exc:
            st.error(str(exc))
    if c2.button("Video banayen", type="primary", key="sh_go", disabled=not text.strip(), use_container_width=True):
        try:
            job = client._request("POST", "/shayari/generate", json=payload).json()
            st.success("Video #%s queue mein hai. Videos page par progress dekhein." % job["id"])
        except Exception as exc:
            st.error(str(exc))
