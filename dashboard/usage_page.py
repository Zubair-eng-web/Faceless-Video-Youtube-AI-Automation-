"""Dashboard: Gemini aur YouTube quota (Task 79)."""
import streamlit as st


def _load(client):
    return client._request("GET", "/usage").json()


def _render(u) -> None:
    a, b, c = st.columns(3)
    limit = u.get("gemini_limit") or 0
    a.metric("Gemini aaj", f"{u['gemini_today']}" + (f" / {limit}" if limit else ""))
    b.metric("Uploads aaj", f"{u['uploads_today']} / {u['upload_limit']}")
    c.metric("YouTube units (andaaza)", f"{u['youtube_units_estimate']} / {u['youtube_units_quota']}")
    st.progress(min(1.0, u["youtube_units_estimate"] / max(1, u["youtube_units_quota"])))
    st.caption(f"Andaaza: aaj lagbhag {u['youtube_uploads_left_estimate']} upload aur ho sakti hain.")
    days = u.get("gemini_days", [])
    if any(d["requests"] for d in days):
        st.markdown("##### Gemini requests, pichle 7 din")
        st.bar_chart({d["day"]: d["requests"] for d in days})
    else:
        st.info("Gemini ka koi record abhi nahi.")
    st.caption(u.get("note", ""))


def usage_section(client) -> None:
    """Dashboard ke andar expander. Masla ho to chup chap chhor deta hai."""
    try:
        u = _load(client)
    except Exception:
        return
    with st.expander("Cost aur quota"):
        _render(u)


def page_usage(client) -> None:
    st.subheader("Cost aur quota")
    try:
        u = _load(client)
    except Exception as exc:
        st.error(f"Usage nahi mila ({type(exc).__name__}). API chal rahi hai?")
        return
    _render(u)