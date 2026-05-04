import os
from pathlib import Path
from typing import List, Dict, Any
import PyPDF2
import logging

logger = logging.getLogger(__name__)


class DocumentLoader:
    """Load documents from multiple formats with metadata extraction."""

    SUPPORTED_FORMATS = {'.txt', '.pdf', '.md'}

    @staticmethod
    def load_documents(data_dir: str = "data") -> List[Dict[str, Any]]:
        """
        Load all documents from data_dir.
        Returns list of dicts with 'content', 'metadata', 'file_name', 'word_count'.
        """
        documents = []
        data_path = Path(data_dir)

        if not data_path.exists():
            logger.warning(f"Data directory {data_dir} not found. Creating it.")
            data_path.mkdir(parents=True, exist_ok=True)
            return documents

        for file_path in data_path.iterdir():
            if file_path.suffix.lower() in DocumentLoader.SUPPORTED_FORMATS:
                logger.info(f"Loading: {file_path.name}")

                if file_path.suffix.lower() == '.pdf':
                    docs = DocumentLoader._load_pdf(file_path)
                elif file_path.suffix.lower() == '.txt':
                    docs = DocumentLoader._load_txt(file_path)
                elif file_path.suffix.lower() == '.md':
                    docs = DocumentLoader._load_md(file_path)

                documents.extend(docs)

        logger.info(f"Loaded {len(documents)} documents from {len(set(d['file_name'] for d in documents))} files")
        return documents

    @staticmethod
    def _load_pdf(file_path: Path) -> List[Dict[str, Any]]:
        """Extract text and metadata from PDF."""
        docs = []
        try:
            with open(file_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)
                num_pages = len(pdf_reader.pages)

                for page_num in range(num_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    word_count = len(text.split())

                    docs.append({
                        'content': text,
                        'file_name': file_path.name,
                        'page': page_num + 1,
                        'word_count': word_count,
                        'metadata': {
                            'source': str(file_path),
                            'file_type': 'pdf',
                            'page': page_num + 1,
                            'total_pages': num_pages
                        }
                    })
        except Exception as e:
            logger.error(f"Error loading PDF {file_path}: {e}")

        return docs

    @staticmethod
    def _load_txt(file_path: Path) -> List[Dict[str, Any]]:
        """Load text file."""
        docs = []
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
                word_count = len(text.split())

                docs.append({
                    'content': text,
                    'file_name': file_path.name,
                    'page': 1,
                    'word_count': word_count,
                    'metadata': {
                        'source': str(file_path),
                        'file_type': 'txt'
                    }
                })
        except Exception as e:
            logger.error(f"Error loading TXT {file_path}: {e}")

        return docs

    @staticmethod
    def _load_md(file_path: Path) -> List[Dict[str, Any]]:
        """Load markdown file."""
        docs = []
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
                word_count = len(text.split())

                docs.append({
                    'content': text,
                    'file_name': file_path.name,
                    'page': 1,
                    'word_count': word_count,
                    'metadata': {
                        'source': str(file_path),
                        'file_type': 'md'
                    }
                })
        except Exception as e:
            logger.error(f"Error loading MD {file_path}: {e}")

        return docs

    @staticmethod
    def get_file_stats(documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate file loading statistics."""
        if not documents:
            return {'total_files': 0, 'total_words': 0, 'file_breakdown': {}}

        file_stats = {}
        total_words = 0

        for doc in documents:
            file_name = doc['file_name']
            word_count = doc.get('word_count', 0)
            total_words += word_count

            if file_name not in file_stats:
                file_stats[file_name] = {'word_count': 0, 'pages': 0}

            file_stats[file_name]['word_count'] += word_count
            if doc.get('page'):
                file_stats[file_name]['pages'] = max(file_stats[file_name]['pages'], doc['page'])

        return {
            'total_files': len(file_stats),
            'total_words': total_words,
            'file_breakdown': file_stats
        }
