import logging
from typing import List, Dict, Any
from enum import Enum

logger = logging.getLogger(__name__)


class ChunkingStrategy(Enum):
    FIXED_SIZE = "fixed_size"
    RECURSIVE = "recursive"
    PARAGRAPH_BASED = "paragraph_based"


class ChunkingManager:
    """Manage different document chunking strategies."""

    @staticmethod
    def chunk_documents(
            documents: List[Dict[str, Any]],
            strategy: ChunkingStrategy = ChunkingStrategy.FIXED_SIZE,
            chunk_size: int = 512,
            overlap: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Chunk documents using specified strategy.
        Returns list of chunks with metadata.
        """
        chunks = []
        chunk_id = 0

        for doc in documents:
            content = doc['content']
            file_name = doc['file_name']
            page = doc.get('page', 1)

            if strategy == ChunkingStrategy.FIXED_SIZE:
                doc_chunks = ChunkingManager._fixed_size_chunking(
                    content, chunk_size, overlap
                )
            elif strategy == ChunkingStrategy.RECURSIVE:
                doc_chunks = ChunkingManager._recursive_chunking(
                    content, chunk_size, overlap
                )
            elif strategy == ChunkingStrategy.PARAGRAPH_BASED:
                doc_chunks = ChunkingManager._paragraph_chunking(
                    content, chunk_size
                )
            else:
                doc_chunks = ChunkingManager._fixed_size_chunking(
                    content, chunk_size, overlap
                )

            for chunk_text in doc_chunks:
                chunks.append({
                    'chunk_id': chunk_id,
                    'content': chunk_text,
                    'file_name': file_name,
                    'page': page,
                    'word_count': len(chunk_text.split()),
                    'metadata': {
                        'source': file_name,
                        'page': page,
                        'chunk_id': chunk_id,
                        'strategy': strategy.value
                    }
                })
                chunk_id += 1

        logger.info(f"Created {len(chunks)} chunks using {strategy.value}")
        return chunks

    @staticmethod
    def _fixed_size_chunking(
            text: str,
            chunk_size: int = 512,
            overlap: int = 50
    ) -> List[str]:
        """Fixed-size chunking by character count."""
        words = text.split()
        chunks = []

        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            if chunk_words:
                chunks.append(' '.join(chunk_words))

        return chunks

    @staticmethod
    def _recursive_chunking(
            text: str,
            chunk_size: int = 512,
            overlap: int = 50
    ) -> List[str]:
        """Recursive chunking respecting paragraph boundaries."""
        separators = ["\n\n", "\n", ". ", " "]
        chunks = []

        def _recursive_split(text_input, separators_list):
            final_chunks = []
            separator = separators_list[-1]

            for separator in separators_list:
                if separator in text_input:
                    splits = text_input.split(separator)
                    break
            else:
                splits = [text_input]

            good_splits = [s for s in splits if len(s.split()) > 0]

            merged_text = ""
            for split in good_splits:
                if len((merged_text + split).split()) < chunk_size:
                    merged_text += separator + split
                else:
                    if merged_text:
                        final_chunks.append(merged_text.strip())
                    merged_text = split

            if merged_text:
                final_chunks.append(merged_text.strip())

            return final_chunks

        chunks = _recursive_split(text, separators)
        return chunks

    @staticmethod
    def _paragraph_chunking(
            text: str,
            chunk_size: int = 512
    ) -> List[str]:
        """Paragraph-based chunking."""
        paragraphs = text.split('\n\n')
        chunks = []
        current_chunk = ""

        for paragraph in paragraphs:
            if len((current_chunk + paragraph).split()) <= chunk_size:
                current_chunk += paragraph + "\n\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = paragraph + "\n\n"

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks

    @staticmethod
    def get_chunking_stats(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate chunking statistics."""
        if not chunks:
            return {
                'total_chunks': 0,
                'avg_chunk_size': 0,
                'min_chunk_size': 0,
                'max_chunk_size': 0,
                'total_words': 0
            }

        chunk_sizes = [len(c['content'].split()) for c in chunks]
        total_words = sum(chunk_sizes)

        return {
            'total_chunks': len(chunks),
            'avg_chunk_size': round(sum(chunk_sizes) / len(chunk_sizes), 2),
            'min_chunk_size': min(chunk_sizes),
            'max_chunk_size': max(chunk_sizes),
            'total_words': total_words
        }
