"""Shayari Studio ka AI Draft tab: draft, qafiya/radeef jaanch, pronunciation test."""
import streamlit as st

from app.services import shayari_draft as sd
from app.services import shayari_pronounce as pron


def _show_rhyme(rep) -> None:
    st.caption(rep["summary"])
    for i in rep["issues"] + rep["balance"]:
        st.caption("Line %d: %s" % (i["line"], i["message"]))
    st.caption("Ye jaanch spelling ke aakhri harf dekhti hai, awaaz nahi: sirf andaza hai.")


def render_draft_tab() -> None:
    st.markdown("#### AI Draft")
    st.warning(sd.NOTICE)
    c1, c2, c3 = st.columns(3)
    topic = c1.text_input("Topic", key="sd_topic")
    language = c2.selectbox("Zaban", list(sd.DRAFT_LANGUAGES), key="sd_lang")
    couplets = c3.number_input("Kitne sher", min_value=1, max_value=sd.MAX_COUPLETS, value=4, step=1, key="sd_couplets")
    c4, c5 = st.columns(2)
    radeef = c4.text_input("Radeef (optional)", key="sd_radeef")
    qafiya = c5.text_input("Qafiya hint (optional)", key="sd_qafiya")
    emotion = st.text_input("Jazba (optional)", key="sd_emotion")
    if st.button("Draft banayein (1 Gemini request)", key="sd_go"):
        try:
            with st.spinner("Draft ban raha hai..."):
                draft = sd.generate_draft(topic, language, int(couplets), emotion, radeef, qafiya)
            st.session_state["sd_draft"] = draft
            st.session_state["sd_text"] = draft["text"]
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))

    draft = st.session_state.get("sd_draft")
    if draft:
        st.caption("Title: %s" % draft["title"])
        text = st.text_area("Draft (aap edit kar sakte hain)", key="sd_text", height=220)
        mode = st.radio("Rhyme jaanch", list(sd.RHYME_MODES), horizontal=True, key="sd_mode")
        _show_rhyme(sd.analyze_rhyme(text, mode))
        for w in draft["warnings"]:
            st.caption("Dhyan: " + w)
        if st.button("Draft save karein", key="sd_save"):
            lines = [x.strip() for x in text.splitlines() if x.strip()]
            saved = dict(draft, text=text, lines=lines, edited=lines != draft["lines"])
            st.success("Save hua: %s" % sd.save_draft(saved))

    with st.expander("Apni shayari ki qafiya/radeef jaanch"):
        own = st.text_area("Shayari (har misra alag line)", key="sd_own", height=140)
        own_mode = st.radio("Mode", list(sd.RHYME_MODES), horizontal=True, key="sd_own_mode")
        if own.strip():
            _show_rhyme(sd.analyze_rhyme(own, own_mode))

    st.markdown("#### Pronunciation test")
    st.caption("Edge TTS ka license UNVERIFIED hai: ye sirf sunne ke liye hai.")
    pt = st.text_input("Lafz ya chhota jumla (max %d harf)" % sd.MAX_PREVIEW_CHARS, key="sd_pt")
    pl = st.selectbox("Zaban", list(sd.VOICES), key="sd_pl")
    prev = None
    if pt.strip():
        try:
            prev = sd.pronounce_preview(pt, pl)
            st.caption("Bolne wala text: %s" % prev["spoken_text"] if prev["changed"]
                       else "Koi pronunciation rule lagu nahi hua.")
        except sd.DraftError as exc:
            st.error(str(exc))
    if st.button("Suno (Edge TTS)", key="sd_say") and prev:
        try:
            path = sd.synthesize_preview(prev["spoken_text"], pl, "output/shayari_preview/pronounce.mp3")
            st.audio(path.read_bytes(), format="audio/mp3")
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))
    r1, r2 = st.columns(2)
    word = r1.text_input("Naya rule: lafz", key="sd_rule_word")
    spelling = r2.text_input("Aise likha jaye", key="sd_rule_spelling")
    if st.button("Rule jodein", key="sd_rule_add"):
        try:
            pron.add_rule(word, spelling)
            st.success("Rule jur gaya.")
        except Exception as exc:  # noqa: BLE001
            st.error(str(exc))