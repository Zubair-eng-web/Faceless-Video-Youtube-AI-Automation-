"""Dashboard: Chat Assistant."""
import streamlit as st

KEY = "chat_msgs"
LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"]
START = "Salam! Main topic ideas, titles aur app ka istemal batane mein madad karta hun. Jaise likhein: 'space par 5 short ideas do'."


def history_for_api(msgs):
    return [{"role": m["role"], "content": m["content"]} for m in msgs]


def make_label(s):
    kind = "Long %d min" % s["minutes"] if s["kind"] == "long" else "Short"
    return f"{kind}: {s['topic']}"


def page_chat(client):
    st.header("Chat Assistant")
    st.caption("Topic ideas, titles aur guide. Har sawal par Gemini ki 1 request lagti hai.")
    msgs = st.session_state.setdefault(KEY, [])
    language = st.selectbox("Video ki language (button se banate waqt)", LANGS, key="chat_lang")
    if st.button("Nayi chat", key="chat_clear"):
        st.session_state[KEY] = []
        st.rerun()

    with st.chat_message("assistant"):
        st.write(START)
    for i, m in enumerate(msgs):
        with st.chat_message(m["role"]):
            st.write(m["content"])
            for j, s in enumerate(m.get("suggestions", [])):
                if st.button("Banayen: " + make_label(s), key=f"chat_make_{i}_{j}"):
                    try:
                        try:
                            from dashboard.create_page import submit
                        except ImportError:
                            from create_page import submit
                        job = submit(client, s["kind"], s["topic"], None, language, 40, s["minutes"])
                        st.success(f"Video #{job['id']} queue mein hai. Videos page par dekhein.")
                    except Exception as exc:
                        st.error(str(exc))

    text = st.chat_input("Apna sawal likhein...")
    if text and text.strip():
        past = history_for_api(msgs)
        msgs.append({"role": "user", "content": text.strip()})
        try:
            r = client.chat(text.strip(), past)
            msgs.append({"role": "assistant", "content": r["reply"], "suggestions": r.get("suggestions", [])})
        except Exception as exc:
            msgs.pop()
            st.error(str(exc))
        st.rerun()
