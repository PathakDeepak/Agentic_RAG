import streamlit as st

from auth import verify_password, hash_password
from database import User, Conversation, Document


def show(db):
    user_id = st.session_state.user_id
    username = st.session_state.username
    email = st.session_state.email
    role = st.session_state.role

    st.header(f"Profile — {username}")

    user = db.query(User).filter(User.id == user_id).first()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Role", role.title())
    total_q = db.query(Conversation).filter(Conversation.user_id == user_id).count()
    c2.metric("Total Queries", total_q)
    total_d = db.query(Document).filter(Document.user_id == user_id).count()
    c3.metric("Documents Uploaded", total_d)
    joined = user.created_at.strftime("%Y-%m-%d") if user and user.created_at else "-"
    c4.metric("Member Since", joined)

    st.divider()
    st.subheader("Account Information")
    st.write(f"**Email:** {email}")
    st.write(f"**Username:** {username}")
    last_login = (
        user.last_login_at.strftime("%Y-%m-%d %H:%M")
        if user and user.last_login_at else "First login"
    )
    st.write(f"**Last Login:** {last_login}")

    st.divider()
    st.subheader("Change Password")

    with st.form("change_password_form"):
        current = st.text_input("Current Password", type="password")
        new_pw = st.text_input("New Password (min 8 characters)", type="password")
        confirm = st.text_input("Confirm New Password", type="password")
        submitted = st.form_submit_button("Update Password", type="primary")

    if submitted:
        if not user:
            st.error("User record not found.")
        elif not verify_password(current, user.password_hash):
            st.error("Current password is incorrect.")
        elif new_pw != confirm:
            st.error("New passwords do not match.")
        elif len(new_pw) < 8:
            st.error("New password must be at least 8 characters.")
        else:
            user.password_hash = hash_password(new_pw)
            db.commit()
            st.success("Password updated successfully.")
