import io
import json
import os
from pathlib import Path

import streamlit as st
import PyPDF2

from database import Document, SystemSetting
from chunking import ChunkingManager, ChunkingStrategy
from embeddings import EmbeddingManager
from tools import ToolRegistry
from agent import AgenticRAGEngine
import llm_config


def _upload_dir(user_id: str) -> Path:
    p = Path(f"uploads/{user_id}")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _chunks_path(user_id: str) -> Path:
    return Path(f"vector_store/{user_id}/chunks.json")


def _save_chunks(user_id: str, chunks: list) -> None:
    path = _chunks_path(user_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False)


def _load_chunks(user_id: str) -> list:
    path = _chunks_path(user_id)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def try_auto_restore(db, user_id: str, api_key: str) -> bool:
    """
    Silently restore agent from ChromaDB on login/page refresh.
    ChromaDB is persistent — no FAISS files or chunks.json needed.
    Returns True if agent restored, False if a fresh index build is needed.
    """
    if st.session_state.get("agent"):
        return True

    try:
        import chromadb as _chromadb
        client = _chromadb.PersistentClient(path="chromadb")
        collection_name = f"user_{user_id}"

        try:
            col = client.get_collection(collection_name)
        except Exception:
            return False  # collection doesn't exist yet

        if col.count() == 0:
            return False

        model = llm_config.get_default_model(db)

        em = EmbeddingManager(collection_name=collection_name)
        em._collection = col
        em._client = client
        em._indexed_chunks = col.count()

        from groq import Groq
        llm_client = Groq(api_key=api_key)
        tool_registry = ToolRegistry(em, llm_client, model=model)

        st.session_state.embedding_manager = em
        st.session_state.agent = AgenticRAGEngine(tool_registry)
        st.session_state.raw_docs = [{"restored": True}]  # truthy sentinel
        return True
    except Exception:
        return False


def _index_path(user_id: str) -> str:
    p = Path(f"vector_store/{user_id}")
    p.mkdir(parents=True, exist_ok=True)
    return str(p / "index.faiss")


def _parse_file(uf):
    """Parse a Streamlit UploadedFile into document dicts."""
    docs = []
    ext = Path(uf.name).suffix.lower()
    if ext == ".pdf":
        reader = PyPDF2.PdfReader(io.BytesIO(uf.read()))
        num_pages = len(reader.pages)
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            docs.append({
                "content": text, "file_name": uf.name,
                "page": i + 1, "word_count": len(text.split()),
                "metadata": {"source": uf.name, "file_type": "pdf",
                              "page": i + 1, "total_pages": num_pages},
            })
    else:
        text = uf.read().decode("utf-8", errors="ignore")
        docs.append({
            "content": text, "file_name": uf.name,
            "page": 1, "word_count": len(text.split()),
            "metadata": {"source": uf.name, "file_type": ext.lstrip(".")},
        })
    return docs


def show(db):
    user_id = st.session_state.user_id
    username = st.session_state.username
    api_key = os.environ.get("GROQ_API_KEY", "")

    st.header("My Documents")

    # ── Storage usage banner ─────────────────────────────────────────────────
    max_docs_row = db.query(SystemSetting).filter(SystemSetting.key == "max_docs_per_user").first()
    max_mb_row = db.query(SystemSetting).filter(SystemSetting.key == "max_file_size_mb").first()
    max_docs = int(max_docs_row.value) if max_docs_row else 20
    max_mb = int(max_mb_row.value) if max_mb_row else 10
    current_count = db.query(Document).filter(Document.user_id == user_id).count()

    c1, c2 = st.columns(2)
    c1.metric("Documents Used", f"{current_count} / {max_docs}")
    c2.metric("Max File Size", f"{max_mb} MB")
    if current_count >= max_docs:
        st.error("Document limit reached. Delete existing files to upload new ones.")

    # ── Upload ───────────────────────────────────────────────────────────────
    st.subheader("Upload Documents")
    uploaded_files = st.file_uploader(
        "Browse and select files (.txt, .md, .pdf)",
        type=["txt", "md", "pdf"],
        accept_multiple_files=True,
        key="doc_uploader",
    )

    if uploaded_files:
        if st.button("Upload & Save", type="primary"):
            # Enforce admin-configured limits
            max_docs = int(db.query(SystemSetting).filter(SystemSetting.key == "max_docs_per_user").first().value if db.query(SystemSetting).filter(SystemSetting.key == "max_docs_per_user").first() else 20)
            max_mb = int(db.query(SystemSetting).filter(SystemSetting.key == "max_file_size_mb").first().value if db.query(SystemSetting).filter(SystemSetting.key == "max_file_size_mb").first() else 10)
            current_count = db.query(Document).filter(Document.user_id == user_id).count()

            blocked = False
            if current_count + len(uploaded_files) > max_docs:
                st.error(f"Upload limit reached. You have {current_count}/{max_docs} documents. Delete some before uploading more.")
                blocked = True

            oversized = [uf.name for uf in uploaded_files if uf.size > max_mb * 1024 * 1024]
            if oversized:
                st.error(f"These files exceed the {max_mb} MB size limit: {', '.join(oversized)}")
                blocked = True

            if not blocked:
                upload_dir = _upload_dir(user_id)
                parsed_docs = []
                db_docs = []
                errors = []
                for uf in uploaded_files:
                    dest = upload_dir / uf.name
                    uf.seek(0)
                    dest.write_bytes(uf.read())
                    uf.seek(0)
                    try:
                        pdocs = _parse_file(uf)
                        parsed_docs.extend(pdocs)
                        wc = sum(d["word_count"] for d in pdocs)
                        db_docs.append(Document(
                            user_id=user_id,
                            username=username,
                            original_filename=uf.name,
                            stored_path=str(dest),
                            file_type=Path(uf.name).suffix.lower().lstrip("."),
                            word_count=wc,
                        ))
                    except Exception as e:
                        errors.append(f"{uf.name}: {e}")

                for d in db_docs:
                    db.add(d)
                db.commit()
                st.session_state.raw_docs = parsed_docs

                if errors:
                    for err in errors:
                        st.error(f"Error reading {err}")
                if parsed_docs:
                    st.success(
                        f"Uploaded {len(db_docs)} file(s). "
                        "Now configure chunking below and click **Build Vector Index**."
                    )

    st.divider()

    # ── Chunking & Index ─────────────────────────────────────────────────────
    st.subheader("Chunking & Index Configuration")

    if not st.session_state.get("raw_docs"):
        st.info("Upload and save documents above to enable chunking.")
    else:
        col1, col2, col3 = st.columns(3)
        strategy = col1.selectbox("Strategy", [s.value for s in ChunkingStrategy], key="strategy")
        chunk_size = col2.slider("Chunk Size (words)", 128, 1024, 512, key="chunk_size")
        overlap = col3.slider("Overlap (words)", 0, 200, 50, key="overlap")

        if st.button("Build Vector Index", type="primary"):
            with st.spinner("Chunking and embedding — this may take a moment..."):
                try:
                    strategy_enum = ChunkingStrategy[strategy.upper()]
                    chunks = ChunkingManager.chunk_documents(
                        st.session_state.raw_docs,
                        strategy=strategy_enum,
                        chunk_size=chunk_size,
                        overlap=overlap,
                    )
                    st.session_state.chunks = chunks

                    model = llm_config.get_default_model(db)

                    em = EmbeddingManager(collection_name=f"user_{user_id}")
                    em.build_index(chunks)
                    st.session_state.embedding_manager = em

                    from groq import Groq
                    llm_client = Groq(api_key=api_key)
                    tool_registry = ToolRegistry(em, llm_client, model=model)
                    st.session_state.agent = AgenticRAGEngine(tool_registry)

                    # Update chunk_count in DB
                    file_chunks: dict = {}
                    for c in chunks:
                        file_chunks[c["file_name"]] = file_chunks.get(c["file_name"], 0) + 1
                    for doc in db.query(Document).filter(Document.user_id == user_id).all():
                        if doc.original_filename in file_chunks:
                            doc.chunk_count = file_chunks[doc.original_filename]
                    db.commit()

                    st.success(f"Index built: {len(chunks)} chunks | model: {model}")
                except Exception as e:
                    st.error(f"Error building index: {e}")

    st.divider()

    # ── My Document List ─────────────────────────────────────────────────────
    st.subheader("My Uploaded Files")
    docs = (
        db.query(Document)
        .filter(Document.user_id == user_id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )

    if not docs:
        st.info("No documents uploaded yet.")
    else:
        for doc in docs:
            ts = doc.uploaded_at.strftime("%Y-%m-%d %H:%M") if doc.uploaded_at else ""
            with st.expander(f"{doc.original_filename}  |  {ts}"):
                c1, c2, c3 = st.columns(3)
                c1.metric("Words", doc.word_count)
                c2.metric("Chunks", doc.chunk_count)
                c3.metric("Type", doc.file_type.upper())
                if st.button("Delete", key=f"del_{doc.id}", type="secondary"):
                    if Path(doc.stored_path).exists():
                        Path(doc.stored_path).unlink()
                    db.delete(doc)
                    db.commit()
                    st.success(f"Deleted {doc.original_filename}")
                    st.rerun()
