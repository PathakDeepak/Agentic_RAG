import logging
import os
from pathlib import Path
from typing import List, Dict, Any, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingManager:
    """
    Embedding + vector store manager.
    Uses ChromaDB (persistent, per-user collection) for storage,
    with sentence-transformers for local embeddings.
    """

    def __init__(
        self,
        index_path: str = "vector_store/default/index.faiss",  # kept for API compat
        chroma_path: str = "chromadb",
        collection_name: str = "default",
    ):
        # Derive collection name from index_path if not explicitly given
        # e.g. "vector_store/abc-123/index.faiss" → collection "user_abc-123"
        if collection_name == "default" and "vector_store/" in index_path:
            user_dir = Path(index_path).parent.name
            collection_name = f"user_{user_dir}"

        self.collection_name = collection_name
        self.model_name = "all-MiniLM-L6-v2"
        self.model = None
        self._chroma_path = chroma_path
        self._client = None
        self._collection = None
        self.chunks_metadata: List[Dict[str, Any]] = []

        # kept for get_embedding_stats compatibility
        self._indexed_chunks = 0

        Path(chroma_path).mkdir(parents=True, exist_ok=True)

    def _get_model(self):
        if self.model is None:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.model_name)
            logger.info("SentenceTransformer model loaded.")
        return self.model

    def _get_collection(self):
        if self._collection is None:
            import chromadb
            self._client = chromadb.PersistentClient(path=self._chroma_path)
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(f"ChromaDB collection '{self.collection_name}' ready.")
        return self._collection

    # ── Public API (same as before) ──────────────────────────────────────────

    def embed_text(self, text: str) -> np.ndarray:
        return self._get_model().encode(text, convert_to_numpy=True).astype(np.float32)

    def embed_chunks(self, chunks: List[Dict[str, Any]]) -> Tuple[np.ndarray, int]:
        texts = [c["content"] for c in chunks]
        matrix = self._get_model().encode(
            texts, convert_to_numpy=True, show_progress_bar=True
        ).astype(np.float32)
        return matrix, matrix.shape[1]

    def build_index(self, chunks: List[Dict[str, Any]]) -> None:
        """Embed chunks and store in ChromaDB. Replaces any existing data."""
        logger.info(f"Building index for collection '{self.collection_name}'...")
        col = self._get_collection()

        # Clear existing data for this user before rebuilding
        existing = col.count()
        if existing > 0:
            col.delete(where={"chunk_id": {"$ne": "__none__"}})
            logger.info(f"Cleared {existing} existing vectors.")

        matrix, _ = self.embed_chunks(chunks)

        ids = [f"chunk_{i}" for i in range(len(chunks))]
        embeddings = matrix.tolist()
        documents = [c["content"] for c in chunks]
        metadatas = [
            {
                "chunk_id": c.get("chunk_id", f"chunk_{i}"),
                "file_name": c.get("file_name", ""),
                "page": str(c.get("page", 1)),
            }
            for i, c in enumerate(chunks)
        ]

        # Upsert in batches of 100
        batch = 100
        for i in range(0, len(chunks), batch):
            col.upsert(
                ids=ids[i:i+batch],
                embeddings=embeddings[i:i+batch],
                documents=documents[i:i+batch],
                metadatas=metadatas[i:i+batch],
            )

        self.chunks_metadata = chunks
        self._indexed_chunks = len(chunks)
        logger.info(f"Index built: {len(chunks)} chunks in '{self.collection_name}'.")

    def load_index(self, chunks: List[Dict[str, Any]]) -> None:
        """
        Restore metadata reference — ChromaDB is already persistent so
        vectors are always there. We just need to re-attach the chunk list.
        """
        col = self._get_collection()
        self.chunks_metadata = chunks
        self._indexed_chunks = col.count()
        logger.info(f"Collection '{self.collection_name}' loaded: {self._indexed_chunks} vectors.")

    def search(
        self,
        query: str,
        k: int = 5,
        metadata_filter: Dict[str, Any] = None,
    ) -> List[Dict[str, Any]]:
        """Return top-k similar chunks."""
        col = self._get_collection()
        if col.count() == 0:
            logger.warning("Collection is empty.")
            return []

        query_vec = self.embed_text(query).tolist()

        where = None
        if metadata_filter and "file_name" in metadata_filter:
            where = {"file_name": {"$eq": metadata_filter["file_name"]}}

        results = col.query(
            query_embeddings=[query_vec],
            n_results=min(k, col.count()),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        output = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            output.append({
                "chunk_id": meta.get("chunk_id", ""),
                "content": doc,
                "file_name": meta.get("file_name", ""),
                "page": int(meta.get("page", 1)),
                "score": float(dist),
                "metadata": meta,
            })

        return output

    def get_embedding_stats(self) -> Dict[str, Any]:
        col = self._get_collection()
        return {
            "indexed_chunks": col.count(),
            "index_dimension": 384,
            "model": self.model_name,
            "backend": "ChromaDB",
            "collection": self.collection_name,
        }
