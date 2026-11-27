"""Voice Library panel (Task 106): profiles, pronunciation dictionary aur apni assets.
AI Voiceover page ke andar 'Voice Library' tab mein dikhta hai. Voice cloning nahi."""
import sys
from pathlib import Path

import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.core.config import settings  # noqa: E402
from app.services import voice_library as lib  # noqa: E402

PREVIEW_DIR = _ROOT / "output" / "voice_library"
SAMPLES = {
    "English": "Hello, welcome to our channel.",
    "Urdu": "\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u06cc\u06a9\u0645\u060c \u06c1\u0645\u0627\u0631\u06d2 \u0686\u06cc\u0646\u0644 \u0645\u06cc\u06ba \u062e\u0648\u0634 \u0622\u0645\u062f\u06cc\u062f\u06d4",
    "Hindi": "\u0928\u092e\u0938\u094d\u0924\u0947, \u0939\u092e\u093e\u0930\u0947 \u091a\u0948\u0928\u0932 \u092e\u0947\u0902 \u0906\u092a\u0915\u093e \u0938\u094d\u0935\u093e\u0917\u0924 \u0939\u0948\u0964",
    "Spanish": "Hola, bienvenidos a nuestro canal.",
    "French": "Bonjour, bienvenue sur notre chaine.",
    "Arabic": "\u0645\u0631\u062d\u0628\u0627\u060c \u0645\u0631\u062d\u0628\u0627 \u0628\u0643\u0645 \u0641\u064a \u0642\u0646\u0627\u062a\u0646\u0627.",
}


def _rerun():
    fn = getattr(st, "rerun", None) or getattr(st, "experimental_rerun")
    fn()


def _label(p):
    return "%s (%s, %s)" % (p["name"], p["kind"], p["language"])


def _preview(path, p, text):
    try:
        res = lib.preview_profile(path, p["id"], text, PREVIEW_DIR)
        st.audio(Path(res["path"]).read_bytes(), format="audio/mp3")
        st.caption("%.1f sec | %s" % (res["duration"], res["voice"]))
    except Exception as exc:
        st.error("Preview nahi bana (internet aur FFmpeg chahiye): %s" % exc)


def _profiles_tab(path):
    kind = st.selectbox("Qism", ["all"] + list(lib.KINDS), key="vl_kind_filter")
    profiles = lib.list_profiles(path, None if kind == "all" else kind)
    with st.expander("Naya profile banayein", expanded=not profiles):
        c1, c2 = st.columns(2)
        new_kind = c1.selectbox("Qism", list(lib.KINDS), key="vl_new_kind")
        language = c2.selectbox("Zaban", list(lib.LANG_PREFIX), key="vl_new_lang")
        voice = st.selectbox("Awaaz (Edge TTS)", lib.available_voices(language), key="vl_new_voice_" + language)
        custom = st.text_input("Ya doosri Edge TTS voice ka naam (optional)", key="vl_new_custom")
        name = st.text_input("Naam", key="vl_new_name")
        rate = st.slider("Raftaar (rate %)", lib.RATE_RANGE[0], lib.RATE_RANGE[1], 0, key="vl_new_rate")
        pitch = st.slider("Pitch (Hz)", lib.PITCH_RANGE[0], lib.PITCH_RANGE[1], 0, key="vl_new_pitch")
        desc = st.text_area("Tafseel (optional)", key="vl_new_desc")
        st.caption("Voice cloning nahi hai. Kisi asli shakhs ki nakal wala kirdar na banayein.")
        if st.button("Profile banayein", key="vl_new_save"):
            try:
                lib.create_profile(path, new_kind, name, language, custom.strip() or voice, rate, pitch, desc)
            except lib.LibraryError as exc:
                st.error(str(exc))
            else:
                st.success("Profile ban gaya. Neeche list mein dekhein.")
                profiles = lib.list_profiles(path, None if kind == "all" else kind)
    if not profiles:
        st.info("Abhi koi profile nahi.")
    for p in profiles:
        with st.container(border=True):
            st.markdown("**%s** - %s" % (p["name"], p["kind"]))
            st.caption("%s | %s | rate %s | pitch %s" % (p["language"], p["voice"], p["rate"], p["pitch"]))
            if p["description"]:
                st.write(p["description"])
            sample = st.text_input("Sample text", value=SAMPLES.get(p["language"], "Hello"), key="vl_sample_%d" % p["id"])
            b1, b2 = st.columns(2)
            if b1.button("Awaaz sunein", key="vl_prev_%d" % p["id"]):
                _preview(path, p, sample)
            if b2.button("Delete", key="vl_del_%d" % p["id"]):
                lib.delete_profile(path, p["id"])
                _rerun()


def _pron_tab(path):
    language = st.selectbox("Zaban", list(lib.LANG_PREFIX), key="vl_pr_lang")
    profiles = lib.list_profiles(path, language=language)
    names = {0: "Global (sab profiles)"}
    names.update({p["id"]: _label(p) for p in profiles})
    scope = st.selectbox("Kis ke liye", list(names), format_func=lambda i: names[i], key="vl_pr_scope_" + language)
    rules = lib.list_pronunciations(path, language, scope)
    if not rules:
        st.info("Is scope mein abhi koi rule nahi.")
    for r in rules:
        c1, c2 = st.columns([4, 1])
        c1.write("%s  ->  %s" % (r["word"], r["spelling"]))
        if c2.button("Delete", key="vl_prdel_%d" % r["id"]):
            lib.delete_pronunciation(path, r["id"])
            _rerun()
    st.markdown("#### Naya rule")
    word = st.text_input("Asli lafz", key="vl_pr_word")
    spelling = st.text_input("Awaaz ke liye spelling", key="vl_pr_spell")
    if st.button("Rule save karein", key="vl_pr_save"):
        try:
            lib.add_pronunciation(path, language, word, spelling, scope)
        except lib.LibraryError as exc:
            st.error(str(exc))
        else:
            st.success("Rule save ho gaya.")
    st.markdown("#### Test")
    test_text = st.text_area("Text", key="vl_pr_test")
    if st.button("Rules lagakar dekhein", key="vl_pr_apply"):
        st.code(lib.apply_pronunciation(path, test_text, language, scope) or "(khali)")


def _assets_tab(path):
    st.caption("Sirf apni banayi hui ya likhi ijazat wali files. License likhna zaroori hai.")
    exts = sorted({e.lstrip(".") for s in lib.ASSET_EXT.values() for e in s})
    up = st.file_uploader("File chunein", type=exts, key="vl_as_file")
    c1, c2 = st.columns(2)
    kind = c1.selectbox("Qism", list(lib.ASSET_KINDS), key="vl_as_kind")
    profiles = lib.list_profiles(path)
    names = {0: "Kisi profile se nahi"}
    names.update({p["id"]: _label(p) for p in profiles})
    scope = c2.selectbox("Profile", list(names), format_func=lambda i: names[i], key="vl_as_scope")
    name = st.text_input("Naam (optional)", key="vl_as_name")
    license_text = st.text_input("License / ijazat (jaise: own work, CC0)", key="vl_as_license")
    source = st.text_input("Source (optional)", key="vl_as_source")
    owner = st.checkbox("Ye asset meri apni hai ya mere paas likhi ijazat hai", key="vl_as_owner")
    if st.button("Asset save karein", key="vl_as_save"):
        if up is None:
            st.warning("Pehle file chunein.")
        else:
            try:
                lib.add_asset_bytes(path, up.name, up.getvalue(), kind, license_text, owner,
                                    name=name or None, profile_id=scope, source=source)
            except lib.LibraryError as exc:
                st.error(str(exc))
            else:
                st.success("Asset save ho gayi.")
    st.markdown("#### Meri assets")
    assets = lib.list_assets(path)
    if not assets:
        st.info("Abhi koi asset nahi.")
    for a in assets:
        with st.container(border=True):
            st.markdown("**%s** - %s" % (a["name"], a["kind"]))
            st.caption("License: %s | %.1f KB" % (a["license"], a["size_bytes"] / 1024.0))
            f = Path(a["path"])
            if f.is_file() and a["kind"] == "image":
                st.image(str(f), width=140)
            elif f.is_file() and a["kind"] == "audio":
                st.audio(f.read_bytes())
            if st.button("Delete", key="vl_asdel_%d" % a["id"]):
                lib.delete_asset(path, a["id"])
                _rerun()


def voice_library_panel(db_path=None):
    path = db_path or settings.db_path
    lib.init_tables(path)
    st.caption("Kirdar, narrator aur host ki awaaz, pronunciation aur apni assets. Voice cloning nahi.")
    t1, t2, t3 = st.tabs(["Profiles", "Pronunciation", "Meri Assets"])
    with t1:
        _profiles_tab(path)
    with t2:
        _pron_tab(path)
    with t3:
        _assets_tab(path)