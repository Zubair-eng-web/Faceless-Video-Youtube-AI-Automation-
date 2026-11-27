"""Light-only theme layer: theme.CSS ke upar override. Har module ka alag accent rang, empty state, toast."""
import html
import re

import streamlit as st

DEFAULT_ACCENT = "#4f46e5"
MODULE_COLORS = {
    "Dashboard": "#4f46e5", "Create Video": "#7c3aed", "Chat Assistant": "#0891b2", "Videos": "#2563eb",
    "My Projects": "#0d9488", "Generate": "#9333ea", "Channels": "#db2777", "Production": "#ea580c",
    "Analytics": "#16a34a", "Variations": "#0284c7", "Long-form": "#4338ca", "Shorts": "#e11d48",
    "Shayari Studio": "#a21caf", "Content Library": "#65a30d", "Thumbnail Studio": "#d97706",
    "AI Voiceover": "#0e7490", "Settings": "#475569", "Profile": "#64748b",
}

LIGHT_CSS = """
:root{--bg:#f6f8fc;--surface:#ffffff;--surface2:#eef2f9;--border:#d9e0ee;--text:#0f172a;--muted:#5b6b86;
--accent:#4f46e5;--accent2:#6366f1;--ok:#16a34a;--warn:#d97706;--bad:#dc2626;}
.stApp{background:var(--bg);color:var(--text);}
header[data-testid="stHeader"]{background:var(--bg);}
.pro-head{background:linear-gradient(135deg,#eef2ff 0%,#ffffff 65%);box-shadow:0 4px 18px rgba(15,23,42,.06);}
.pro-pill{background:rgba(22,163,74,.10);border-color:rgba(22,163,74,.35);}
.sb-logo{background:var(--accent);}
section[data-testid="stSidebar"]{background:var(--surface);}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){
  background:color-mix(in srgb,var(--accent) 12%,white);border-color:color-mix(in srgb,var(--accent) 45%,white);}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p{color:var(--accent);font-weight:600;}
div[data-testid="stVerticalBlockBorderWrapper"],div[data-testid="stExpander"],div[data-testid="stForm"],
div[data-testid="stMetric"]{box-shadow:0 1px 6px rgba(15,23,42,.06);}
.stButton>button,.stFormSubmitButton>button,.stDownloadButton>button{background:var(--surface);color:var(--text);border-color:var(--border);}
.stButton>button:hover,.stFormSubmitButton>button:hover{border-color:var(--accent);color:var(--accent);background:var(--surface2);}
.stButton>button[kind="primary"],.stFormSubmitButton>button[kind="primary"]{background:var(--accent);color:#fff;border:none;
  box-shadow:0 3px 10px color-mix(in srgb,var(--accent) 35%,transparent);}
.stButton>button[kind="primary"]:hover{color:#fff;background:var(--accent);filter:brightness(1.08);}
.stTextInput input,.stTextArea textarea,.stNumberInput input,div[data-baseweb="select"]>div{background:#fff !important;color:var(--text) !important;}
.stTextInput input:focus,.stTextArea textarea:focus{border-color:var(--accent) !important;box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent) !important;}
section[data-testid="stSidebar"] div[data-baseweb="input"],section[data-testid="stSidebar"] div[data-baseweb="base-input"]{background:#fff !important;}
code,pre{background:var(--surface2) !important;}
::-webkit-scrollbar-thumb{background:#c3cde0;}
div[data-baseweb="tab-highlight"]{background:var(--accent) !important;}
.module-bar{height:4px;border-radius:4px;background:var(--accent);margin:0 0 12px 0;}
.empty-state{text-align:center;padding:36px 20px;border:1px dashed var(--border);border-radius:14px;background:var(--surface);color:var(--muted);}
.empty-state .es-icon{font-size:2rem;}
.empty-state .es-title{font-weight:650;color:var(--text);margin-top:6px;}
.empty-state .es-hint{font-size:.9rem;margin-top:4px;}
"""


def accent_for(page: str) -> str:
    return MODULE_COLORS.get(page, DEFAULT_ACCENT)


def accent_css(page: str) -> str:
    c = accent_for(page)
    return f"<style>:root{{--accent:{c};--accent2:{c};}}</style><div class=\"module-bar\"></div>"


def apply_module_accent(page: str) -> None:
    st.markdown(accent_css(page), unsafe_allow_html=True)


def empty_state_html(title: str, hint: str = "", icon: str = "\U0001F4ED") -> str:
    return (f'<div class="empty-state"><div class="es-icon">{html.escape(icon)}</div>'
            f'<div class="es-title">{html.escape(title)}</div><div class="es-hint">{html.escape(hint)}</div></div>')


def toast(message: str, icon: str = "\u2705") -> None:
    if hasattr(st, "toast"):
        st.toast(message, icon=icon)
    else:  # purana Streamlit
        st.success(message)


def is_hex(color: str) -> bool:
    return bool(re.fullmatch(r"#[0-9a-fA-F]{6}", color))