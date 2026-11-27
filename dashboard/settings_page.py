"""Dashboard: Settings page."""
import streamlit as st

try:
    from dashboard.long_page import call
except ImportError:
    from long_page import call

PRIVACY = ["private", "unlisted", "public"]


def page_settings(client):
    st.subheader("Settings")
    data = call(client, "GET", "/settings/app")
    cur = data["values"]
    st.caption("Sirf ye 5 settings yahan se badal sakti hain. API key alag panel se badalti hai.")
    with st.form("app_settings"):
        auto_pub = st.checkbox("Auto publish (approved + schedule wali videos khud upload)", value=cur["AUTO_PUBLISH"])
        auto_prod = st.checkbox("Auto produce (channel schedule par Shorts khud banen, Gemini quota lagta hai)", value=cur["AUTO_PRODUCE"])
        auto_appr = st.checkbox("Long-form auto approve (sirf 'ready' videos)", value=cur["LONG_AUTO_APPROVE"])
        privacy = st.selectbox("Default privacy", PRIVACY, index=PRIVACY.index(cur["DEFAULT_PRIVACY"]))
        limit = st.number_input("Roz ki upload limit", 1, 50, int(cur["DAILY_UPLOAD_LIMIT"]))
        go = st.form_submit_button("Save", type="primary")
    if go:
        res = call(client, "POST", "/settings/app", json={
            "AUTO_PUBLISH": auto_pub, "AUTO_PRODUCE": auto_prod, "LONG_AUTO_APPROVE": auto_appr,
            "DEFAULT_PRIVACY": privacy, "DAILY_UPLOAD_LIMIT": int(limit)})
        st.success(res["message"])
    st.info("Restart zaroori: " + ", ".join(data["restart_needed_for"]) + ". Uvicorn wala terminal band karke dobara chalayein.")
