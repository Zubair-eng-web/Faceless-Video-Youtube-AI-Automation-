"""Channels page par YouTube connect: API se Google ka link le kar button dikhana."""
import streamlit as st


def result_message(value):
    if value == "ok":
        return ("success", "YouTube channel connect ho gaya")
    if value == "error":
        return ("error", "YouTube connect nahi ho saka, dobara koshish karein")
    return None


def show_result():
    msg = result_message(st.query_params.get("yt"))
    if msg:
        getattr(st, msg[0])(msg[1])
        try:
            del st.query_params["yt"]
        except KeyError:
            pass


def panel(client, channel):
    cid = channel["id"]
    try:
        connected = bool(client._request("GET", f"/channels/{cid}/youtube/status").json().get("connected"))
    except Exception:
        connected = None
    if connected is True:
        st.caption("YouTube: CONNECTED")
    elif connected is False:
        st.caption("YouTube: connect nahi hai")
    key = f"yt_url_{cid}"
    label = "Dobara connect karein" if connected else "YouTube connect karein"
    if st.button(label, key=f"yt_btn_{cid}"):
        try:
            st.session_state[key] = client._request("POST", f"/channels/{cid}/youtube/connect").json()["url"]
        except Exception as exc:
            st.error(str(exc))
    if st.session_state.get(key):
        st.link_button("Google par login karein", st.session_state[key])
        st.caption("Wohi YouTube channel chunein jis par videos upload karni hain.")
