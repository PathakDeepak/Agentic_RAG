from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from database import User, Conversation, Document, SystemSetting


def show(db):
    st.header("Admin Dashboard")

    # ── Top metrics ──────────────────────────────────────────────────────────
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active == True).count()
    total_conv = db.query(Conversation).count()
    total_docs = db.query(Document).count()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Users", total_users)
    c2.metric("Active Users", active_users)
    c3.metric("Total Queries", total_conv)
    c4.metric("Total Documents", total_docs)

    st.divider()

    # ── Charts ───────────────────────────────────────────────────────────────
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    recent = db.query(Conversation).filter(Conversation.timestamp >= seven_days_ago).all()

    if recent:
        df = pd.DataFrame([
            {"date": r.timestamp.date(), "tool": r.tool_used or "unknown"}
            for r in recent
        ])

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Queries — Last 7 Days")
            daily = df.groupby("date").size().reset_index(name="count")
            fig = px.bar(daily, x="date", y="count",
                         labels={"date": "Date", "count": "Queries"},
                         color_discrete_sequence=["#4F8BF9"])
            fig.update_layout(margin=dict(t=10, b=10))
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.subheader("Tool Usage Distribution")
            tool_counts = df["tool"].value_counts().reset_index()
            tool_counts.columns = ["Tool", "Count"]
            fig2 = px.pie(tool_counts, names="Tool", values="Count",
                          color_discrete_sequence=px.colors.qualitative.Set2)
            fig2.update_layout(margin=dict(t=10, b=10))
            st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No queries in the last 7 days — charts will appear once users start querying.")

    st.divider()

    # ── Top users ────────────────────────────────────────────────────────────
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Top Users by Query Count")
        all_conv = db.query(Conversation).all()
        if all_conv:
            counts: dict = {}
            for c in all_conv:
                counts[c.username] = counts.get(c.username, 0) + 1
            df_top = (
                pd.DataFrame(list(counts.items()), columns=["Username", "Queries"])
                .sort_values("Queries", ascending=False)
                .head(10)
            )
            st.dataframe(df_top, use_container_width=True, hide_index=True)
        else:
            st.info("No queries yet.")

    with col2:
        st.subheader("Recent Logins")
        recent_users = (
            db.query(User)
            .filter(User.last_login_at.isnot(None))
            .order_by(User.last_login_at.desc())
            .limit(10)
            .all()
        )
        if recent_users:
            login_data = [
                {"Username": u.username, "Role": u.role,
                 "Last Login": u.last_login_at.strftime("%Y-%m-%d %H:%M") if u.last_login_at else "-"}
                for u in recent_users
            ]
            st.dataframe(pd.DataFrame(login_data), use_container_width=True, hide_index=True)
        else:
            st.info("No login data yet.")

    st.divider()

    # ── System info ──────────────────────────────────────────────────────────
    st.subheader("Current System Settings")
    settings = {s.key: s.value for s in db.query(SystemSetting).all()}
    cols = st.columns(len(settings) or 1)
    for i, (k, v) in enumerate(settings.items()):
        cols[i % len(cols)].metric(k.replace("_", " ").title(), v)
