import json
from datetime import datetime

import pandas as pd
import streamlit as st

from database import Conversation, User


def show(db):
    st.header("All Conversations")

    # ── Filters ──────────────────────────────────────────────────────────────
    col1, col2, col3 = st.columns(3)
    users = db.query(User).order_by(User.username).all()
    user_options = ["All Users"] + [u.username for u in users]
    selected_user = col1.selectbox("Filter by User", user_options)
    tool_options = ["All Tools", "retriever", "filter", "elaborator"]
    selected_tool = col2.selectbox("Filter by Tool", tool_options)
    search_kw = col3.text_input("Keyword search")

    query = db.query(Conversation).order_by(Conversation.timestamp.desc())
    if selected_user != "All Users":
        query = query.filter(Conversation.username == selected_user)
    if selected_tool != "All Tools":
        query = query.filter(Conversation.tool_used == selected_tool)

    rows = query.all()
    if search_kw:
        rows = [
            r for r in rows
            if search_kw.lower() in (r.query or "").lower()
            or search_kw.lower() in (r.answer or "").lower()
        ]

    c1, c2, c3 = st.columns(3)
    c1.metric("Matching Conversations", len(rows))
    violations = sum(1 for r in rows if not r.guardrail_passed)
    c2.metric("Safety Violations", violations)
    avg_t = round(sum(r.execution_time_ms or 0 for r in rows) / len(rows), 1) if rows else 0
    c3.metric("Avg Response Time", f"{avg_t} ms")

    if rows:
        data = [
            {
                "User": r.username,
                "Query": r.query[:80],
                "Tool": (r.tool_used or "").upper(),
                "Time (ms)": r.execution_time_ms,
                "Safe": "Yes" if r.guardrail_passed else "No",
                "Model": r.model_used or "-",
                "Date": r.timestamp.strftime("%Y-%m-%d %H:%M") if r.timestamp else "",
            }
            for r in rows
        ]
        col1, col2 = st.columns(2)
        col1.download_button(
            "Download as CSV",
            pd.DataFrame(data).to_csv(index=False),
            file_name=f"all_conversations_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        col2.download_button(
            "Download as JSON",
            json.dumps(
                [{"user": r.username, "query": r.query, "tool": r.tool_used,
                  "answer": r.answer, "timestamp": str(r.timestamp)}
                 for r in rows],
                indent=2,
            ),
            file_name=f"all_conversations_{datetime.now().strftime('%Y%m%d')}.json",
            mime="application/json",
            use_container_width=True,
        )

    st.divider()

    for i, r in enumerate(rows):
        ts = r.timestamp.strftime("%Y-%m-%d %H:%M") if r.timestamp else ""
        safe_icon = "✅" if r.guardrail_passed else "❌"
        label = (
            f"{safe_icon} {r.username}  |  {ts}  |  "
            f"{(r.tool_used or '').upper()}  |  {r.query[:60]}"
        )
        with st.expander(label):
            c1, c2, c3, c4 = st.columns(4)
            c1.write(f"**User:** {r.username}")
            c2.write(f"**Tool:** {(r.tool_used or '').upper()}")
            c3.write(f"**Time:** {r.execution_time_ms} ms")
            c4.write(f"**Safe:** {'Yes' if r.guardrail_passed else 'No'}")
            if not r.guardrail_passed and r.guardrail_violations:
                st.warning("Violations: " + ", ".join(r.guardrail_violations))
            st.write("**Query:**", r.query)
            st.write("**Reasoning:**", r.tool_reasoning or "-")
            st.write("**Answer:**")
            st.success(r.answer or "")
