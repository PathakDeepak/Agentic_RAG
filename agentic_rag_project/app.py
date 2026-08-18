import logging
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

Path("logs").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/rag_system.log"),
        logging.StreamHandler(),
    ],
)

from database import get_db, seed_defaults              # noqa: E402
import views.login_view as login_view                   # noqa: E402
import views.user_documents as user_documents           # noqa: E402
import views.user_query as user_query                   # noqa: E402
import views.user_history as user_history               # noqa: E402
import views.user_profile as user_profile               # noqa: E402
import views.admin_dashboard as admin_dashboard         # noqa: E402
import views.admin_users as admin_users                 # noqa: E402
import views.admin_conversations as admin_conversations # noqa: E402
import views.admin_documents as admin_documents         # noqa: E402
import views.admin_settings as admin_settings           # noqa: E402
import views.admin_audit as admin_audit                 # noqa: E402
from views.user_documents import try_auto_restore       # noqa: E402

st.set_page_config(
    page_title="Agentic RAG Platform",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── App background ── */
[data-testid="stAppViewContainer"] {
    background: #0f1117;
}
[data-testid="stHeader"] { background: transparent; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1a1a2e 0%, #16213e 60%, #0f3460 100%) !important;
    border-right: 1px solid rgba(167,139,250,0.15);
}
[data-testid="stSidebar"] * { color: rgba(255,255,255,0.85) !important; }

/* ── Nav radio buttons → pill nav ── */
[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 4px;
    display: flex;
    flex-direction: column;
}
[data-testid="stSidebar"] [role="radiogroup"] label {
    display: flex !important;
    align-items: center !important;
    padding: 0.55rem 1rem !important;
    border-radius: 10px !important;
    font-size: 0.9rem !important;
    font-weight: 500 !important;
    cursor: pointer !important;
    transition: background 0.18s, color 0.18s !important;
    color: rgba(255,255,255,0.65) !important;
    border: none !important;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: rgba(167,139,250,0.12) !important;
    color: #fff !important;
}
[data-testid="stSidebar"] [role="radiogroup"] label[data-baseweb="radio"]:has(input:checked),
[data-testid="stSidebar"] [role="radiogroup"] label[data-checked="true"] {
    background: rgba(124,58,237,0.35) !important;
    color: #c4b5fd !important;
}
/* hide the actual radio dot */
[data-testid="stSidebar"] [role="radiogroup"] [data-testid="stMarkdownContainer"] p {
    font-size: 0.9rem !important;
}
[data-testid="stSidebar"] span[data-baseweb="radio"] > div:first-child {
    display: none !important;
}

/* ── Sidebar logout button ── */
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
    background: rgba(239,68,68,0.12) !important;
    border: 1px solid rgba(239,68,68,0.3) !important;
    border-radius: 10px !important;
    color: #fca5a5 !important;
    font-weight: 600 !important;
    transition: background 0.18s !important;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {
    background: rgba(239,68,68,0.25) !important;
}

/* ── Main content area ── */
[data-testid="stMainBlockContainer"] {
    padding-top: 1.5rem;
}

/* ── Page headings ── */
h1 { color: #e2e8f0 !important; font-weight: 700 !important; letter-spacing: -0.5px; }
h2 { color: #cbd5e1 !important; font-weight: 600 !important; }
h3 { color: #94a3b8 !important; }

/* ── Metric cards ── */
[data-testid="stMetric"] {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 12px;
    padding: 1rem 1.2rem;
}
[data-testid="stMetricLabel"] { color: #94a3b8 !important; font-size: 0.8rem !important; }
[data-testid="stMetricValue"] { color: #e2e8f0 !important; font-weight: 700 !important; }

/* ── Buttons (primary) ── */
[data-testid="stBaseButton-primary"] {
    background: linear-gradient(90deg, #7c3aed, #a78bfa) !important;
    border: none !important;
    border-radius: 10px !important;
    color: #fff !important;
    font-weight: 600 !important;
    transition: opacity 0.18s, transform 0.1s !important;
}
[data-testid="stBaseButton-primary"]:hover {
    opacity: 0.88 !important;
    transform: translateY(-1px);
}
[data-testid="stFormSubmitButton"] > button {
    background: linear-gradient(90deg, #7c3aed, #a78bfa) !important;
    border: none !important;
    border-radius: 10px !important;
    color: #fff !important;
    font-weight: 600 !important;
}

/* ── Text inputs ── */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input {
    background: rgba(255,255,255,0.05) !important;
    border: 1px solid rgba(255,255,255,0.12) !important;
    border-radius: 10px !important;
    color: #e2e8f0 !important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
    border-color: #a78bfa !important;
    box-shadow: 0 0 0 2px rgba(167,139,250,0.2) !important;
}
label { color: #94a3b8 !important; font-size: 0.85rem !important; }

/* ── Selectbox / multiselect ── */
[data-testid="stSelectbox"] > div > div,
[data-baseweb="select"] > div {
    background: rgba(255,255,255,0.05) !important;
    border: 1px solid rgba(255,255,255,0.12) !important;
    border-radius: 10px !important;
    color: #e2e8f0 !important;
}

/* ── Tabs (content area) ── */
[data-testid="stTabs"] button {
    color: rgba(255,255,255,0.5) !important;
    font-weight: 600;
}
[data-testid="stTabs"] button[aria-selected="true"] {
    color: #a78bfa !important;
    border-bottom-color: #a78bfa !important;
}

/* ── Dataframe / table ── */
[data-testid="stDataFrame"] {
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid rgba(255,255,255,0.08);
}

/* ── Expander ── */
[data-testid="stExpander"] {
    background: rgba(255,255,255,0.03) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 12px !important;
}

/* ── Alerts ── */
[data-testid="stAlert"] { border-radius: 10px !important; }

/* ── Dividers ── */
hr { border-color: rgba(255,255,255,0.08) !important; }

/* ── Success / info boxes ── */
[data-testid="stAlert"][data-type="success"] {
    background: rgba(16,185,129,0.1) !important;
    border: 1px solid rgba(16,185,129,0.25) !important;
}
[data-testid="stAlert"][data-type="info"] {
    background: rgba(99,102,241,0.1) !important;
    border: 1px solid rgba(99,102,241,0.25) !important;
}
[data-testid="stAlert"][data-type="error"] {
    background: rgba(239,68,68,0.1) !important;
    border: 1px solid rgba(239,68,68,0.3) !important;
}
[data-testid="stAlert"][data-type="warning"] {
    background: rgba(245,158,11,0.1) !important;
    border: 1px solid rgba(245,158,11,0.25) !important;
}

/* ── File uploader ── */
[data-testid="stFileUploaderDropzone"] {
    background: rgba(124,58,237,0.06) !important;
    border: 2px dashed rgba(124,58,237,0.35) !important;
    border-radius: 12px !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(167,139,250,0.3); border-radius: 3px; }

/* ── Hide the "Press Enter to submit/apply" input hint (keeps the Enter-to-submit behavior itself) ── */
[data-testid="InputInstructions"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

# ── Database initialisation ───────────────────────────────────────────────────
if "db" not in st.session_state:
    st.session_state.db = get_db()
    seed_defaults(st.session_state.db)

db = st.session_state.db

# ── Authentication gate ───────────────────────────────────────────────────────
if not st.session_state.get("logged_in"):
    login_view.show(db)
    st.stop()

# ── Auto-restore agent (silent) ───────────────────────────────────────────────
if st.session_state.role == "user" and not st.session_state.get("agent"):
    api_key = os.environ.get("GROQ_API_KEY", "")
    try_auto_restore(db, st.session_state.user_id, api_key)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    # Brand
    st.markdown("""
    <div style="padding:1rem 0.5rem 0.8rem; display:flex; align-items:center; gap:0.7rem;">
        <span style="font-size:2rem;">🤖</span>
        <div>
            <div style="font-size:1.1rem; font-weight:700; color:#e2e8f0; line-height:1.1;">Agentic RAG</div>
            <div style="font-size:0.72rem; color:rgba(255,255,255,0.4); letter-spacing:0.5px;">KNOWLEDGE PLATFORM</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # User badge
    role_color = "#f59e0b" if st.session_state.role == "admin" else "#a78bfa"
    role_label = "Admin" if st.session_state.role == "admin" else "User"
    st.markdown(f"""
    <div style="
        margin: 0 0 1rem 0;
        padding: 0.6rem 0.9rem;
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 10px;
        display: flex; align-items: center; gap: 0.7rem;
    ">
        <div style="
            width:34px; height:34px; border-radius:50%;
            background: linear-gradient(135deg, #7c3aed, #a78bfa);
            display:flex; align-items:center; justify-content:center;
            font-weight:700; font-size:0.9rem; color:#fff; flex-shrink:0;
        ">{st.session_state.username[0].upper()}</div>
        <div style="overflow:hidden;">
            <div style="font-weight:600; font-size:0.88rem; color:#e2e8f0;
                        white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                {st.session_state.username}
            </div>
            <div style="font-size:0.72rem; font-weight:600;
                        color:{role_color}; letter-spacing:0.3px;">{role_label.upper()}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Navigation
    if st.session_state.role == "admin":
        nav_options = [
            "📊  Dashboard",
            "👥  Users",
            "💬  All Conversations",
            "📁  All Documents",
            "⚙️  Settings",
            "📋  Audit Log",
        ]
    else:
        nav_options = [
            "📂  Documents",
            "🔍  Query",
            "🕑  History",
            "👤  Profile",
        ]

    st.markdown('<div style="font-size:0.7rem; color:rgba(255,255,255,0.3); '
                'letter-spacing:1px; padding: 0.3rem 0.2rem 0.4rem; font-weight:600;">'
                'NAVIGATION</div>', unsafe_allow_html=True)

    page = st.radio("", nav_options, label_visibility="collapsed")

    st.markdown("<div style='flex:1'></div>", unsafe_allow_html=True)
    st.divider()

    # Agent status indicator (users only)
    if st.session_state.role == "user":
        agent_ready = bool(st.session_state.get("agent"))
        dot = "🟢" if agent_ready else "🔴"
        status_text = "Index loaded" if agent_ready else "No index — upload docs"
        st.markdown(f"""
        <div style="font-size:0.78rem; color:rgba(255,255,255,0.4);
                    padding:0.4rem 0.2rem; margin-bottom:0.5rem;">
            {dot} &nbsp;{status_text}
        </div>
        """, unsafe_allow_html=True)

    if st.button("Sign Out", use_container_width=True, key="logout_btn"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

# ── Route ─────────────────────────────────────────────────────────────────────
if st.session_state.role == "admin":
    if "Dashboard" in page:
        admin_dashboard.show(db)
    elif "Users" in page:
        admin_users.show(db)
    elif "All Conversations" in page:
        admin_conversations.show(db)
    elif "All Documents" in page:
        admin_documents.show(db)
    elif "Settings" in page:
        admin_settings.show(db)
    elif "Audit Log" in page:
        admin_audit.show(db)
else:
    if "Documents" in page:
        user_documents.show(db)
    elif "Query" in page:
        user_query.show(db)
    elif "History" in page:
        user_history.show(db)
    elif "Profile" in page:
        user_profile.show(db)
