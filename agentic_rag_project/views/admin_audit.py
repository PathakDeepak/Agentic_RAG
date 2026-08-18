from datetime import datetime

import pandas as pd
import streamlit as st

from database import AuditLog, User


def show(db):
    st.header("Audit Log")
    st.caption("Records admin actions (CREATE_USER, DELETE_USER, CHANGE_ROLE…), user logins (USER_LOGIN), and user queries (USER_QUERY). To see full query details and answers, use **All Conversations**.")

    users = db.query(User).order_by(User.username).all()
    user_options = ["All Users"] + [u.username for u in users]
    col1, col2 = st.columns(2)
    selected = col1.selectbox("Filter by Actor", user_options)
    search = col2.text_input("Search action or detail")

    query = db.query(AuditLog).order_by(AuditLog.timestamp.desc())
    if selected != "All Users":
        query = query.filter(AuditLog.actor_username == selected)
    rows = query.limit(1000).all()

    if search:
        rows = [
            r for r in rows
            if search.lower() in r.action.lower()
            or search.lower() in (r.detail or "").lower()
            or search.lower() in (r.target_username or "").lower()
        ]

    st.metric("Log Entries Shown", len(rows))

    data = [
        {
            "Timestamp": r.timestamp.strftime("%Y-%m-%d %H:%M:%S") if r.timestamp else "",
            "Actor": r.actor_username,
            "Action": r.action,
            "Target": r.target_username or "-",
            "Detail": r.detail or "-",
        }
        for r in rows
    ]

    if data:
        st.download_button(
            "Download Audit Log as CSV",
            pd.DataFrame(data).to_csv(index=False),
            file_name=f"audit_log_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
        )
        st.divider()
        st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else:
        st.info("No audit log entries found.")
