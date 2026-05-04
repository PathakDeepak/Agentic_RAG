import os
import numpy as np
import logging
from typing import List, Dict, Any, Tuple
import faiss

logger = logging.getLogger(__name__)


class EmbeddingManager:
    """Handle embeddings and FAISS vector store."""

    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        index_path: str = "vector_store/index.faiss"
    ):
        """Initialize with OpenAI API key and base URL."""
        try:
            from openai import OpenAI
        except ImportError:
            logger.error("OpenAI library not installed. Install with: pip install openai")
            raise

        # Use provided credentials or environment variables
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")

        if not self.api_key:
            raise ValueError("OpenAI API key not found. Set OPENAI_API_KEY environment variable or pass api_key parameter.")

        logger.info(f"Using API Key: {self.api_key[:20]}...")
        logger.info(f"Using Base URL: {self.base_url}")

        # Initialize OpenAI client with custom base URL if provided
        try:
            if self.base_url:
                # For Vocareum or other custom endpoints
                self.client = OpenAI(
                    api_key=self.api_key,
                    base_url=self.base_url,
                    timeout=60.0  # Add explicit timeout
                )
                logger.info("✅ OpenAI client initialized with custom base URL")
            else:
                self.client = OpenAI(api_key=self.api_key)
                logger.info("✅ OpenAI client initialized with default endpoint")
        except TypeError as e:
            if "proxies" in str(e):
                logger.warning("Proxies parameter issue detected, retrying with alternative method...")
                try:
                    # Alternative initialization without timeout parameter
                    self.client = OpenAI(
                        api_key=self.api_key,
                        base_url=self.base_url
                    )
                    logger.info("✅ OpenAI client initialized (alternative method)")
                except Exception as e2:
                    logger.error(f"❌ Alternative initialization also failed: {e2}")
                    raise
            else:
                logger.error(f"❌ Error initializing OpenAI client: {e}")
                raise
        except Exception as e:
            logger.error(f"❌ Error initializing OpenAI client: {e}")
            raise

        self.index_path = index_path
        self.model = "text-embedding-3-small"
        self.index = None
        self.chunks_metadata = []

        os.makedirs(os.path.dirname(index_path) or "vector_store", exist_ok=True)

    def embed_text(self, text: str) -> np.ndarray:
        """Get embedding for a single text."""
        try:
            response = self.client.embeddings.create(
                input=text,
                model=self.model
            )
            return np.array(response.data[0].embedding, dtype=np.float32)
        except Exception as e:
            logger.error(f"Error embedding text: {e}")
            raise

    def embed_chunks(self, chunks: List[Dict[str, Any]]) -> Tuple[np.ndarray, int]:
        """
        Embed all chunks and return embedding matrix.
        Returns (embedding_matrix, embedding_dimension)
        """
        logger.info(f"Embedding {len(chunks)} chunks...")

        embeddings = []
        batch_size = 50

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            texts = [c['content'] for c in batch]

            try:
                response = self.client.embeddings.create(
                    input=texts,
                    model=self.model
                )
                for embedding_obj in response.data:
                    embeddings.append(np.array(embedding_obj.embedding, dtype=np.float32))

                logger.info(f"Embedded {min(i + batch_size, len(chunks))}/{len(chunks)} chunks")
            except Exception as e:
                logger.error(f"Error embedding batch: {e}")
                raise

        embedding_matrix = np.array(embeddings)
        logger.info(f"Created embedding matrix: {embedding_matrix.shape}")

        return embedding_matrix, embedding_matrix.shape[1]

    def build_index(self, chunks: List[Dict[str, Any]]) -> None:
        """Build and save FAISS index."""
        logger.info("Building FAISS index...")

        embedding_matrix, dim = self.embed_chunks(chunks)

        # Create FAISS index
        self.index = faiss.IndexFlatL2(dim)
        self.index.add(embedding_matrix)
        self.chunks_metadata = chunks

        # Save index
        faiss.write_index(self.index, self.index_path)
        logger.info(f"Index saved to {self.index_path}")

    def load_index(self, chunks: List[Dict[str, Any]]) -> None:
        """Load existing FAISS index."""
        if os.path.exists(self.index_path):
            self.index = faiss.read_index(self.index_path)
            self.chunks_metadata = chunks
            logger.info(f"Loaded index from {self.index_path}")
        else:
            logger.warning("Index not found. Building new index...")
            self.build_index(chunks)

    def search(
            self,
            query: str,
            k: int = 5,
            metadata_filter: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar chunks.
        Returns top-k most similar chunks with scores.
        """
        if self.index is None:
            logger.error("Index not loaded. Call build_index first.")
            return []

        # Embed query
        query_embedding = self.embed_text(query)
        query_embedding = np.array([query_embedding], dtype=np.float32)

        # Search
        distances, indices = self.index.search(query_embedding, k * 2)  # Get more for filtering

        results = []
        count = 0

        for idx, distance in zip(indices[0], distances[0]):
            if idx < len(self.chunks_metadata):
                chunk = self.chunks_metadata[idx]

                # Apply metadata filter if provided
                if metadata_filter:
                    if not self._matches_filter(chunk, metadata_filter):
                        continue

                results.append({
                    'chunk_id': chunk['chunk_id'],
                    'content': chunk['content'],
                    'file_name': chunk['file_name'],
                    'page': chunk.get('page', 1),
                    'score': float(distance),
                    'metadata': chunk['metadata']
                })
                count += 1

                if count >= k:
                    break

        logger.info(f"Found {len(results)} similar chunks for query")
        return results

    @staticmethod
    def _matches_filter(chunk: Dict[str, Any], filter_dict: Dict[str, Any]) -> bool:
        """Check if chunk matches metadata filter."""
        for key, value in filter_dict.items():
            if key == 'file_name':
                if chunk['file_name'].lower() != value.lower():
                    return False
            elif key in chunk['metadata']:
                if chunk['metadata'][key] != value:
                    return False
        return True

    def get_embedding_stats(self) -> Dict[str, Any]:
        """Get embedding statistics."""
        if self.index is None:
            return {'indexed_chunks': 0, 'index_dimension': 0}

        return {
            'indexed_chunks': self.index.ntotal,
            'index_dimension': self.index.d,
            'model': self.model,
            'index_path': self.index_path
        }
