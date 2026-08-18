from pathlib import Path

import pandas as pd
import streamlit as st

from database import Document, User


def show(db):
    st.header("All User Documents")

    users = db.query(User).order_by(User.username).all()
    user_options = ["All Users"] + [u.username for u in users]
    col1, col2 = st.columns(2)
    selected_user = col1.selectbox("Filter by User", user_options)
    type_options = ["All Types", "txt", "pdf", "md"]
    selected_type = col2.selectbox("Filter by Type", type_options)

    query = db.query(Document).order_by(Document.uploaded_at.desc())
    if selected_user != "All Users":
        query = query.filter(Document.username == selected_user)
    if selected_type != "All Types":
        query = query.filter(Document.file_type == selected_type)
    docs = query.all()

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Documents", len(docs))
    c2.metric("Total Words", sum(d.word_count for d in docs))
    c3.metric("Total Chunks", sum(d.chunk_count for d in docs))

    if docs:
        data = [
            {
                "User": d.username,
                "Filename": d.original_filename,
                "Type": d.file_type.upper(),
                "Words": d.word_count,
                "Chunks": d.chunk_count,
                "Uploaded": d.uploaded_at.strftime("%Y-%m-%d %H:%M") if d.uploaded_at else "-",
            }
            for d in docs
        ]
        st.download_button(
            "Download Document List as CSV",
            pd.DataFrame(data).to_csv(index=False),
            file_name="all_documents.csv",
            mime="text/csv",
        )

    st.divider()

    for doc in docs:
        ts = doc.uploaded_at.strftime("%Y-%m-%d %H:%M") if doc.uploaded_at else ""
        label = f"{doc.username}  |  {doc.original_filename}  |  {ts}"
        with st.expander(label):
            c1, c2, c3 = st.columns(3)
            c1.metric("Words", doc.word_count)
            c2.metric("Chunks", doc.chunk_count)
            c3.metric("Type", doc.file_type.upper())
            st.caption(f"Stored at: `{doc.stored_path}`")
            if st.button("Delete", key=f"adel_{doc.id}", type="secondary"):
                if Path(doc.stored_path).exists():
                    Path(doc.stored_path).unlink()
                db.delete(doc)
                db.commit()
                st.success(f"Deleted {doc.original_filename}")
                st.rerun()
