"""Dashboard login: email + password, verification, reset code, logout, profile."""
import streamlit as st

from app.api.auth import load_env
from app.services.supabase_auth import AuthError, SupabaseAuth
from app.services import oauth_google
from dashboard.api_client import ApiClient

SKEY = "auth_session"


def auth_required() -> bool:
    on = load_env("AUTH_REQUIRED").lower() in ("1", "true", "yes", "on")
    return on and SupabaseAuth.from_env() is not None


def get_session():
    return st.session_state.get(SKEY)


def fresh_session(auth):
    s = get_session()
    if s and auth.needs_refresh(s):
        try:
            new = auth.refresh(s["refresh_token"])
            new["email"] = new["email"] or s.get("email", "")
            st.session_state[SKEY] = s = new
        except AuthError:
            st.session_state.pop(SKEY, None)
            return None
    return s


def client_for_session(api_url):
    """Login hai to user ka token, warna purana API_TOKEN wala client."""
    auth = SupabaseAuth.from_env()
    s = fresh_session(auth) if auth else None
    if s:
        return ApiClient(api_url, token="", bearer=s["access_token"])  # token="" taake API_TOKEN (admin) na lage
    return ApiClient(api_url)


def _google_callback(auth):
    qp = st.query_params
    error = qp.get("error")
    if error:
        description = qp.get("error_description")
        qp.clear()
        st.error(f"Google login nahi ho saka: {description or error}")
        return None
    code, state = qp.get("code"), qp.get("s")
    if not code and not state:
        return None
    if not code or not state:
        qp.clear()
        st.error("Google login callback mukammal nahi; dobara koshish karein.")
        return None
    try:
        session = oauth_google.finish_google(auth, code, state)
    except AuthError as exc:
        st.query_params.clear()
        st.error(f"Google login nahi ho saka: {exc}")
        return None
    st.query_params.clear()
    return session


def gate() -> bool:
    if not auth_required():
        return True
    auth = SupabaseAuth.from_env()
    if fresh_session(auth):
        return True
    session = _google_callback(auth)
    if session:
        _store(session)
    render_login(auth)
    return False


def _store(session):
    st.session_state[SKEY] = session
    st.rerun()


def render_login(auth):
    st.markdown("<div class='pro-head'><div><div class='pro-title'>YouTube AI Automation</div>"
                "<div class='pro-sub'>Login karein ya naya account banayein</div></div></div>", unsafe_allow_html=True)
    tab_in, tab_up, tab_reset = st.tabs(["Login", "Signup", "Forgot password"])
    if load_env("GOOGLE_LOGIN").lower() in ("1", "true", "yes", "on"):
        base = load_env("DASHBOARD_URL") or "http://localhost:8501"
        try:
            st.link_button("Google se login", oauth_google.start_google(auth, base))
        except Exception as exc:
            st.warning(f"Google login abhi available nahi: {exc}")

    with tab_in:
        with st.form("login_form"):
            email = st.text_input("Email", key="li_email")
            password = st.text_input("Password", type="password", key="li_pw")
            go = st.form_submit_button("Login", type="primary")
        if go:
            try:
                _store(auth.sign_in(email, password))
            except AuthError as exc:
                st.error(str(exc))

    with tab_up:
        with st.form("signup_form"):
            email = st.text_input("Email", key="su_email")
            password = st.text_input("Password (kam az kam 8 harf)", type="password", key="su_pw")
            again = st.text_input("Password dobara", type="password", key="su_pw2")
            go = st.form_submit_button("Account banayein", type="primary")
        if go:
            if password != again:
                st.error("Dono password barabar nahi hain")
            else:
                try:
                    r = auth.sign_up(email, password)
                    if r["session"]:
                        _store(r["session"])
                    st.success("Account ban gaya. Email par verification link bheja gaya hai. "
                               "Link kholne ke baad Login tab se andar aayein. Spam folder bhi dekhein.")
                except AuthError as exc:
                    st.error(str(exc))

    with tab_reset:
        st.caption("Pehle email par 6 digit code mangwayein, phir code ke saath naya password rakhein.")
        with st.form("reset_send"):
            email = st.text_input("Email", key="rs_email")
            send = st.form_submit_button("Code bhejein")
        if send:
            try:
                auth.send_reset_code(email)
                st.session_state["reset_email"] = email.strip().lower()
                st.success("Agar ye email registered hai to code bhej diya gaya hai.")
            except AuthError as exc:
                st.error(str(exc))
        if st.session_state.get("reset_email"):
            with st.form("reset_confirm"):
                code = st.text_input("Email wala code", key="rs_code")
                new = st.text_input("Naya password", type="password", key="rs_pw")
                again = st.text_input("Naya password dobara", type="password", key="rs_pw2")
                go = st.form_submit_button("Password badlein", type="primary")
            if go:
                if new != again:
                    st.error("Dono password barabar nahi hain")
                else:
                    try:
                        session = auth.verify_reset_code(st.session_state["reset_email"], code)
                        auth.update_password(session["access_token"], new)
                        st.session_state.pop("reset_email", None)
                        _store(session)
                    except AuthError as exc:
                        st.error(str(exc))


def logout():
    auth = SupabaseAuth.from_env()
    s = get_session()
    if auth and s:
        auth.sign_out(s["access_token"])
    st.session_state.pop(SKEY, None)
    st.rerun()


def sidebar_user():
    s = get_session()
    if not s:
        return
    st.divider()
    st.caption(f"Login: {s.get('email') or 'user'}")
    if st.button("Logout", key="sb_logout", use_container_width=True):
        logout()


def page_profile(client):
    st.header("Profile")
    try:
        me = client._request("GET", "/auth/me").json()
    except Exception as exc:
        st.error(str(exc))
        return
    user, s = me.get("user"), get_session()
    if not me.get("auth"):
        st.info("API par login band hai (sirf local istemal).")
        return
    if user and user.get("id") == "service":
        st.write("Aap **API_TOKEN** (service admin) se andar hain. Role: **admin**")
    elif user:
        st.write(f"Email: **{user['email']}**")
        st.write(f"Role: **{user['role']}**")
        st.caption(f"User id: {user['id']}")
    if s:
        st.markdown("---")
        with st.form("pw_change"):
            new = st.text_input("Naya password", type="password")
            again = st.text_input("Naya password dobara", type="password")
            go = st.form_submit_button("Password badlein")
        if go:
            if new != again:
                st.error("Dono password barabar nahi hain")
            else:
                try:
                    SupabaseAuth.from_env().update_password(s["access_token"], new)
                    st.success("Password badal gaya")
                except AuthError as exc:
                    st.error(str(exc))
        if st.button("Logout", key="profile_logout"):
            logout()
