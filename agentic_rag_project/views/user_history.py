import json
from datetime import datetime

import pandas as pd
import streamlit as st

from database import Conversation, ConversationThread


def show(db):
    user_id = st.session_state.user_id

    st.header("My Conversation History")

    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.timestamp.desc())
        .all()
    )

    if not rows:
        st.info("No conversations yet. Run some queries in the **Query** tab first.")
        return

    thread_titles = {
        t.id: t.title
        for t in db.query(ConversationThread).filter(ConversationThread.user_id == user_id).all()
    }

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Queries", len(rows))
    avg_t = round(sum(r.execution_time_ms or 0 for r in rows) / len(rows), 1)
    c2.metric("Avg Response Time", f"{avg_t} ms")
    violations = sum(1 for r in rows if not r.guardrail_passed)
    c3.metric("Safety Violations", violations)

    st.divider()

    search = st.text_input("Search conversations:", placeholder="keyword in query or answer...")
    filtered = rows
    if search:
        filtered = [
            r for r in rows
            if search.lower() in (r.query or "").lower()
            or search.lower() in (r.answer or "").lower()
        ]
        st.caption(f"{len(filtered)} result(s) for '{search}'")

    col1, col2 = st.columns(2)
    data = [
        {
            "Conversation": thread_titles.get(r.thread_id, "-"),
            "Query": r.query[:80],
            "Tool": (r.tool_used or "").upper(),
            "Time (ms)": r.execution_time_ms,
            "Safe": "Yes" if r.guardrail_passed else "No",
            "Model": r.model_used or "-",
            "Date": r.timestamp.strftime("%Y-%m-%d %H:%M") if r.timestamp else "",
        }
        for r in filtered
    ]
    if data:
        col1.download_button(
            "Download as CSV",
            pd.DataFrame(data).to_csv(index=False),
            file_name=f"my_history_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        col2.download_button(
            "Download as JSON",
            json.dumps(
                [{"query": r.query, "tool": r.tool_used, "answer": r.answer,
                  "timestamp": str(r.timestamp), "execution_time_ms": r.execution_time_ms}
                 for r in filtered],
                indent=2,
            ),
            file_name=f"my_history_{datetime.now().strftime('%Y%m%d')}.json",
            mime="application/json",
            use_container_width=True,
        )

    st.divider()

    for i, r in enumerate(filtered):
        ts = r.timestamp.strftime("%Y-%m-%d %H:%M") if r.timestamp else ""
        thread_label = thread_titles.get(r.thread_id, "-")
        label = f"#{len(filtered) - i}  {ts}  |  {thread_label}  |  {(r.tool_used or '').upper()}  |  {r.query[:65]}"
        with st.expander(label):
            c1, c2, c3 = st.columns(3)
            c1.write(f"**Tool:** {(r.tool_used or '').upper()}")
            c2.write(f"**Time:** {r.execution_time_ms} ms")
            c3.write(f"**Safe:** {'Yes' if r.guardrail_passed else 'No'}")
            st.write("**Query:**", r.query)
            st.write("**Reasoning:**", r.tool_reasoning or "-")
            st.write("**Answer:**")
            st.success(r.answer or "")
