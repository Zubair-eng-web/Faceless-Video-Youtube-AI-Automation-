"""Light-only skin: har page ka apna accent rang. Sirf CSS, kisi page ka logic nahi badalta."""
import streamlit as st

DEFAULT_ACCENT = "#7C3AED"
ACCENTS = {
    "Dashboard": "#7C3AED", "Analytics": "#7C3AED",
    "Create Video": "#0E7490", "Shorts": "#0E7490", "Generate": "#2563EB", "Variations": "#2563EB",
    "Long-form": "#1D4ED8", "Chat Assistant": "#2563EB",
    "Videos": "#0F766E", "Channels": "#0F766E", "Content Library": "#0F766E", "Thumbnail Studio": "#0F766E",
    "Shayari Studio": "#7E22CE", "AI Voiceover": "#7E22CE",
    "My Projects": "#0F766E", "Production": "#475569", "Settings": "#475569", "Profile": "#475569",
}

CSS = """
<style>
:root { color-scheme: light; --accent: __ACCENT__; --ink: #111827; --muted: #6B7280; --line: #E5E7EB; --bg: #F7F7FB; }
html, body, [data-testid="stAppViewContainer"], .stApp { background: var(--bg) !important; color: var(--ink); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; max-width: 1240px; }
h1, h2, h3, h4 { color: var(--ink); font-weight: 650; letter-spacing: -0.01em; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid var(--line); }
[data-testid="stSidebar"] [role="radiogroup"] { gap: 2px; }
[data-testid="stSidebar"] [role="radiogroup"] label { padding: 7px 10px; border-radius: 8px; width: 100%; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: #F3F4F6; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background: color-mix(in srgb, var(--accent) 12%, white); }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p { color: var(--accent); font-weight: 650; }
[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
[data-testid="stMetricValue"] { color: var(--accent); font-weight: 700; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 12px; background: #FFFFFF; }
div[data-testid="stExpander"] { background: #FFFFFF; border: 1px solid var(--line); border-radius: 12px; }
button[kind="primary"], button[data-testid="stBaseButton-primary"] { background: var(--accent) !important; border-color: var(--accent) !important; color: #fff !important; border-radius: 8px; font-weight: 600; }
button[kind="secondary"], button[data-testid="stBaseButton-secondary"] { border-radius: 8px; border: 1px solid var(--line); background: #FFFFFF; color: var(--ink); }
input, textarea, [data-baseweb="select"] > div { border-radius: 8px !important; border-color: #D1D5DB !important; background: #FFFFFF !important; }
button[role="tab"][aria-selected="true"] { color: var(--accent); }
div[data-baseweb="tab-highlight"] { background-color: var(--accent) !important; }
[data-testid="stProgress"] > div > div > div > div { background-color: var(--accent); }
.pro-head { background: #FFFFFF; border: 1px solid var(--line); border-left: 5px solid var(--accent); border-radius: 12px; padding: 14px 18px; margin-bottom: 14px; }
.pro-title { font-size: 1.25rem; font-weight: 700; color: var(--ink); }
.pro-sub { color: var(--muted); font-size: .9rem; }
footer { visibility: hidden; }
</style>
"""


def css_for(page=None) -> str:
    return CSS.replace("__ACCENT__", ACCENTS.get(page or "", DEFAULT_ACCENT))


def inject_skin(page=None) -> None:
    st.markdown(css_for(page), unsafe_allow_html=True)