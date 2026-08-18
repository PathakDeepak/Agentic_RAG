from datetime import datetime

import streamlit as st

from auth import audit
from database import Conversation, ConversationThread
import llm_config


def _get_or_create_active_thread(db, user_id):
    threads = (
        db.query(ConversationThread)
        .filter(ConversationThread.user_id == user_id)
        .order_by(ConversationThread.updated_at.desc())
        .all()
    )
    if not threads:
        thread = ConversationThread(user_id=user_id)
        db.add(thread)
        db.commit()
        threads = [thread]

    active_id = st.session_state.get("active_thread_id")
    if not active_id or active_id not in {t.id for t in threads}:
        active_id = threads[0].id
        st.session_state["active_thread_id"] = active_id
    return threads, active_id


def _show_thread_bar(db, user_id):
    threads, active_thread_id = _get_or_create_active_thread(db, user_id)
    options = [t.id for t in threads]
    labels = {t.id: (t.title or "New Conversation")[:40] for t in threads}

    # `thread_selector`'s widget state persists across reruns once set, so any
    # programmatic change to active_thread_id must also overwrite this key —
    # otherwise the widget snaps back to its previously remembered value.
    # That write MUST happen via on_click (runs before the widget is
    # re-instantiated on rerun) — writing to it after the widget has already
    # rendered in the same script pass raises a StreamlitAPIException.
    st.session_state.setdefault("thread_selector", active_thread_id)

    def _create_new_thread():
        new_thread = ConversationThread(user_id=user_id)
        db.add(new_thread)
        db.commit()
        st.session_state["active_thread_id"] = new_thread.id
        st.session_state["thread_selector"] = new_thread.id

    def _delete_active_thread():
        db.query(Conversation).filter(Conversation.thread_id == active_thread_id).delete()
        db.query(ConversationThread).filter(ConversationThread.id == active_thread_id).delete()
        db.commit()
        st.session_state.pop("active_thread_id", None)
        st.session_state.pop("thread_selector", None)

    col_sel, col_new, col_del = st.columns([4, 1, 1])
    selected = col_sel.selectbox(
        "Conversation",
        options,
        format_func=lambda tid: labels[tid],
        key="thread_selector",
        filter_mode=None,  # click-to-select only, no type-to-filter text entry
        label_visibility="collapsed",
    )
    if selected != active_thread_id:
        st.session_state["active_thread_id"] = selected
        st.rerun()

    col_new.button("+ New", use_container_width=True, on_click=_create_new_thread)
    col_del.button("Delete", use_container_width=True, on_click=_delete_active_thread)

    return active_thread_id


def show(db):
    user_id = st.session_state.user_id
    username = st.session_state.username

    st.header("Query Your Documents")

    if not st.session_state.get("agent"):
        st.warning(
            "No index loaded. Go to the **Documents** tab, upload files, "
            "and click **Build Vector Index** first."
        )
        return

    active_thread_id = _show_thread_bar(db, user_id)

    st.divider()

    em = st.session_state.get("embedding_manager")
    if em:
        stats = em.get_embedding_stats()
        c1, c2, c3 = st.columns(3)
        c1.metric("Indexed Chunks", stats.get("indexed_chunks", 0))
        c2.metric("Embedding Dim", stats.get("index_dimension", 0))
        c3.metric("Embedding Model", stats.get("model", "-"))

    st.divider()

    available_models = llm_config.get_available_models(db)
    default_model = llm_config.get_default_model(db)

    col_k, col_model = st.columns(2)
    k = col_k.slider("Top-K results to retrieve", 3, 20, 5, key="query_k")
    model = col_model.selectbox(
        "Model",
        available_models,
        index=available_models.index(default_model) if default_model in available_models else 0,
        key="query_model",
        help="Choose which LLM answers this query.",
    ) if available_models else None
    if not available_models:
        st.error("No LLM models configured. Ask an admin to add one in Settings.")

    prefill = st.session_state.pop("prefill_query", "")
    query = st.text_area(
        "Your question:",
        value=prefill,
        height=100,
        placeholder="Ask anything about your documents...",
    )

    col1, col2 = st.columns(2)
    submit = col1.button("Submit Query", type="primary", use_container_width=True)
    if col2.button("Clear", use_container_width=True):
        st.rerun()

    if submit and not available_models:
        st.error("No LLM models configured. Ask an admin to add one in Settings.")
    elif submit and query.strip():
        with st.spinner("Processing your query..."):
            try:
                # Only the single most recent successfully-answered turn in
                # this thread is passed as follow-up context — keeps every
                # query's token cost bounded regardless of thread length.
                last_row = (
                    db.query(Conversation)
                    .filter(Conversation.thread_id == active_thread_id, Conversation.guardrail_passed == True)  # noqa: E712
                    .order_by(Conversation.timestamp.desc())
                    .first()
                )
                history = [{"query": last_row.query, "answer": last_row.answer}] if last_row else []

                response = st.session_state.agent.process_query(
                    query.strip(), k=k, model=model, history=history
                )

                db.add(Conversation(
                    user_id=user_id,
                    username=username,
                    thread_id=active_thread_id,
                    query=response.query,
                    tool_used=response.tool_used,
                    tool_reasoning=response.tool_reasoning,
                    answer=response.answer,
                    guardrail_passed=response.guardrail_check,
                    guardrail_violations=response.guardrail_violations,
                    execution_time_ms=response.execution_time_ms,
                    model_used=model,
                ))

                thread = db.query(ConversationThread).filter(ConversationThread.id == active_thread_id).first()
                if thread:
                    thread.updated_at = datetime.utcnow()
                    if thread.title == "New Conversation":
                        thread.title = query.strip()[:50]

                db.commit()
                audit(db, user_id, username, "USER_QUERY",
                      detail=f"tool={response.tool_used} | safe={response.guardrail_check} | q={response.query[:80]}")

                st.rerun()

            except Exception as e:
                st.error(f"Query error: {e}")

    elif submit:
        st.warning("Please enter a question.")

    st.divider()

    # Persistent chat thread, scoped to the active conversation — survives
    # switching tabs, and each turn is durably stored (full detail also
    # viewable on the History tab).
    thread_rows = (
        db.query(Conversation)
        .filter(Conversation.thread_id == active_thread_id)
        .order_by(Conversation.timestamp.desc())
        .all()
    )
    if thread_rows:
        st.subheader("Conversation")
        for row in thread_rows:
            with st.chat_message("user"):
                st.write(row.query)
            with st.chat_message("assistant"):
                st.write(row.answer)
                st.caption(
                    f"{(row.tool_used or '').upper()} · {row.execution_time_ms} ms · "
                    f"{'Safe' if row.guardrail_passed else 'Flagged'}"
                )
                if not row.guardrail_passed and row.guardrail_violations:
                    st.warning("Safety guardrail triggered: " + ", ".join(row.guardrail_violations))
        st.divider()

    st.subheader("Sample Queries to Try")
    samples = [
        "What is machine learning?",
        "from artificial_intelligence_history.txt what happened in 2012?",
        "Please carefully explain how blockchain consensus mechanisms work",
        "What are the main types of cyberattacks and how to defend against them?",
        "Thoroughly describe the impacts of climate change on human society",
        "Who was the first human to go to space and when?",
    ]
    cols = st.columns(2)
    for i, s in enumerate(samples):
        if cols[i % 2].button(s, key=f"sq_{i}"):
            st.session_state["prefill_query"] = s
            st.rerun()
