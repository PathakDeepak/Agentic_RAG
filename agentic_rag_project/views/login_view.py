import streamlit as st

from auth import authenticate, register, audit
from database import SystemSetting


_CSS = """
<style>
/* ── Page background ── */
[data-testid="stAppViewContainer"] {
    background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    min-height: 100vh;
}
[data-testid="stHeader"] { background: transparent; }

/* ── Center card ── */
.login-card {
    background: rgba(255, 255, 255, 0.06);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 20px;
    padding: 2.5rem 2.8rem 2rem;
    box-shadow: 0 8px 40px rgba(0,0,0,0.45);
    max-width: 460px;
    margin: 0 auto;
}

/* ── Logo / heading ── */
.login-logo {
    font-size: 3rem;
    text-align: center;
    margin-bottom: 0.2rem;
}
.login-title {
    font-size: 1.7rem;
    font-weight: 700;
    text-align: center;
    color: #ffffff;
    margin-bottom: 0.1rem;
    letter-spacing: -0.5px;
}
.login-sub {
    text-align: center;
    color: rgba(255,255,255,0.5);
    font-size: 0.9rem;
    margin-bottom: 1.8rem;
}

/* ── Tabs ── */
[data-testid="stTabs"] button {
    color: rgba(255,255,255,0.55) !important;
    font-weight: 600;
    font-size: 0.95rem;
}
[data-testid="stTabs"] button[aria-selected="true"] {
    color: #a78bfa !important;
    border-bottom-color: #a78bfa !important;
}

/* ── Inputs ── */
[data-testid="stTextInput"] > div > div > input {
    background: rgba(255,255,255,0.07) !important;
    border: 1px solid rgba(255,255,255,0.15) !important;
    border-radius: 10px !important;
    color: #fff !important;
    padding: 0.65rem 0.9rem !important;
    transition: border-color 0.2s;
}
[data-testid="stTextInput"] > div > div > input:focus {
    border-color: #a78bfa !important;
    box-shadow: 0 0 0 2px rgba(167,139,250,0.25) !important;
}
[data-testid="stTextInput"] label {
    color: rgba(255,255,255,0.75) !important;
    font-size: 0.85rem !important;
    font-weight: 500;
}

/* ── Primary button ── */
[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"],
[data-testid="stFormSubmitButton"] > button {
    background: linear-gradient(90deg, #7c3aed, #a78bfa) !important;
    border: none !important;
    border-radius: 10px !important;
    color: #fff !important;
    font-weight: 600 !important;
    font-size: 1rem !important;
    padding: 0.65rem !important;
    transition: opacity 0.2s, transform 0.1s;
}
[data-testid="stFormSubmitButton"] > button:hover {
    opacity: 0.9 !important;
    transform: translateY(-1px);
}

/* ── Divider ── */
hr { border-color: rgba(255,255,255,0.1) !important; }

/* ── Alert boxes ── */
[data-testid="stAlert"] {
    border-radius: 10px !important;
}

/* ── Footer badge ── */
.login-footer {
    text-align: center;
    color: rgba(255,255,255,0.25);
    font-size: 0.75rem;
    margin-top: 1.5rem;
}
</style>
"""


def show(db):
    st.markdown(_CSS, unsafe_allow_html=True)

    allow_reg_row = db.query(SystemSetting).filter(SystemSetting.key == "allow_registration").first()
    allow_registration = (allow_reg_row.value == "true") if allow_reg_row else True

    # Centered narrow column
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        st.markdown('<div class="login-card">', unsafe_allow_html=True)
        st.markdown('<div class="login-logo">🤖</div>', unsafe_allow_html=True)
        st.markdown('<div class="login-title">Agentic RAG</div>', unsafe_allow_html=True)
        st.markdown('<div class="login-sub">Company Internal Knowledge Assistant</div>', unsafe_allow_html=True)

        tab_labels = ["Login", "Register"] if allow_registration else ["Login"]
        tabs = st.tabs(tab_labels)

        # ── Login tab ──────────────────────────────────────────────────────────
        with tabs[0]:
            with st.form("login_form"):
                email = st.text_input("Email or Username", placeholder="you@company.com")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

            if submitted:
                if not email or not password:
                    st.error("Please fill in all fields.")
                else:
                    user, err = authenticate(db, email, password)
                    if err:
                        st.error(err)
                    else:
                        audit(db, user.id, user.username, "USER_LOGIN",
                              detail=f"role={user.role}")
                        st.session_state.logged_in = True
                        st.session_state.user_id = user.id
                        st.session_state.username = user.username
                        st.session_state.email = user.email
                        st.session_state.role = user.role
                        st.rerun()

        # ── Register tab ───────────────────────────────────────────────────────
        if allow_registration and len(tabs) > 1:
            with tabs[1]:
                with st.form("register_form"):
                    reg_email = st.text_input("Email", placeholder="you@company.com")
                    reg_username = st.text_input("Username", placeholder="john_doe")
                    reg_password = st.text_input(
                        "Password", type="password",
                        placeholder="Min 8 characters",
                    )
                    reg_confirm = st.text_input(
                        "Confirm Password", type="password",
                        placeholder="Repeat password",
                    )
                    reg_submitted = st.form_submit_button(
                        "Create Account", use_container_width=True, type="primary"
                    )

                if reg_submitted:
                    if not reg_email or not reg_username or not reg_password:
                        st.error("Please fill in all fields.")
                    elif reg_password != reg_confirm:
                        st.error("Passwords do not match.")
                    elif len(reg_password) < 8:
                        st.error("Password must be at least 8 characters.")
                    else:
                        user, err = register(db, reg_email, reg_username, reg_password)
                        if err:
                            st.error(err)
                        else:
                            st.success("Account created! Switch to the Login tab to sign in.")

        st.markdown('<div class="login-footer">Powered by Groq · sentence-transformers · ChromaDB</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
