import streamlit as st

from auth import register, hash_password, audit
from database import User, Conversation, Document


def show(db):
    actor_id = st.session_state.user_id
    actor_name = st.session_state.username

    st.header("User Management")

    # ── Create user ──────────────────────────────────────────────────────────
    with st.expander("Create New User"):
        with st.form("create_user_form"):
            col1, col2 = st.columns(2)
            email = col1.text_input("Email")
            username = col2.text_input("Username")
            col3, col4 = st.columns(2)
            password = col3.text_input("Password", type="password")
            role = col4.selectbox("Role", ["user", "admin"])
            submitted = st.form_submit_button("Create User", type="primary")

        if submitted:
            user, err = register(db, email, username, password, role=role)
            if err:
                st.error(err)
            else:
                audit(db, actor_id, actor_name, "CREATE_USER",
                      user.id, user.username, f"Created {role} account")
                st.success(f"User '{username}' created successfully.")
                st.rerun()

    st.divider()

    # ── Search & list ────────────────────────────────────────────────────────
    col1, col2 = st.columns([3, 1])
    search = col1.text_input("Search users:", placeholder="username or email")
    role_filter = col2.selectbox("Role filter", ["All", "user", "admin"])

    users = db.query(User).order_by(User.created_at.desc()).all()
    if search:
        users = [u for u in users
                 if search.lower() in u.username.lower()
                 or search.lower() in u.email.lower()]
    if role_filter != "All":
        users = [u for u in users if u.role == role_filter]

    st.caption(f"{len(users)} user(s) found")

    for user in users:
        q_count = db.query(Conversation).filter(Conversation.user_id == user.id).count()
        d_count = db.query(Document).filter(Document.user_id == user.id).count()
        status_icon = "✅" if user.is_active else "🚫"
        label = (
            f"{status_icon} {user.username}  |  {user.email}  |  "
            f"{user.role.upper()}  |  {q_count} queries  |  {d_count} docs"
        )

        with st.expander(label):
            c1, c2, c3, c4 = st.columns(4)
            c1.write(f"**Joined:** {user.created_at.strftime('%Y-%m-%d') if user.created_at else '-'}")
            c2.write(f"**Last Login:** {user.last_login_at.strftime('%Y-%m-%d %H:%M') if user.last_login_at else 'Never'}")
            c3.write(f"**Login Attempts:** {user.login_attempts}")
            c4.write(f"**Status:** {'Active' if user.is_active else 'Disabled'}")

            if user.id != actor_id:
                col1, col2, col3, col4 = st.columns(4)

                btn_label = "Disable" if user.is_active else "Enable"
                if col1.button(btn_label, key=f"toggle_{user.id}"):
                    user.is_active = not user.is_active
                    db.commit()
                    action = "DISABLE_USER" if not user.is_active else "ENABLE_USER"
                    audit(db, actor_id, actor_name, action, user.id, user.username)
                    st.rerun()

                promo_label = "Make Admin" if user.role == "user" else "Make User"
                if col2.button(promo_label, key=f"role_{user.id}"):
                    user.role = "admin" if user.role == "user" else "user"
                    db.commit()
                    audit(db, actor_id, actor_name, "CHANGE_ROLE", user.id, user.username,
                          f"Role set to {user.role}")
                    st.rerun()

                if col3.button("Unlock", key=f"unlock_{user.id}"):
                    user.login_attempts = 0
                    db.commit()
                    audit(db, actor_id, actor_name, "UNLOCK_USER", user.id, user.username)
                    st.success(f"{user.username} unlocked.")
                    st.rerun()

                if col4.button("Delete", key=f"del_{user.id}", type="secondary"):
                    username_del = user.username
                    db.delete(user)
                    db.commit()
                    audit(db, actor_id, actor_name, "DELETE_USER", user.id, username_del)
                    st.warning(f"User {username_del} deleted.")
                    st.rerun()
            else:
                st.caption("(This is your own account — cannot modify self here)")

            # Reset password form
            with st.form(f"reset_pw_{user.id}"):
                new_pw = st.text_input("Set New Password", type="password", key=f"npw_{user.id}")
                if st.form_submit_button("Reset Password"):
                    if len(new_pw) < 8:
                        st.error("Password must be at least 8 characters.")
                    else:
                        user.password_hash = hash_password(new_pw)
                        user.login_attempts = 0
                        db.commit()
                        audit(db, actor_id, actor_name, "RESET_PASSWORD", user.id, user.username)
                        st.success(f"Password reset for {user.username}.")
