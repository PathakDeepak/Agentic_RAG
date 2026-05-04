import logging
import re
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ToolType(Enum):
    """Available tool types."""
    RETRIEVER = "retriever"
    FILTER = "filter"
    ELABORATOR = "elaborator"


@dataclass
class ToolResult:
    """Result from tool execution."""
    tool_used: ToolType
    result: str
    reasoning: str
    metadata: Dict[str, Any]


class ToolSelector:
    """Intelligently select which tool to use."""

    # Detection patterns
    FILE_PATTERNS = [
        #r'from\s+file\s+(\w+(?:\.\w+)?)',
        r'from\s+(\w+(?:\.\w+)?)',
        r'file:\s*(\S+)',
        r'in\s+file\s+(\w+(?:\.\w+)?)'
    ]

    ELABORATION_PATTERNS = [
        r'\b(carefully|detailed|thoroughly|comprehensive|in-depth|extensive)\b',
        r'please\s+(explain|elaborate|describe)',
        r'(more|further)\s+(details|information|explanation)'
    ]

    @staticmethod
    def detect_tool(query: str) -> ToolType:
        """Detect which tool should handle this query."""
        query_lower = query.lower()

        # Check for file/metadata queries
        for pattern in ToolSelector.FILE_PATTERNS:
            if re.search(pattern, query_lower):
                logger.info(f"Detected Filter Tool pattern: {pattern}")
                return ToolType.FILTER

        # Check for elaboration requests
        for pattern in ToolSelector.ELABORATION_PATTERNS:
            if re.search(pattern, query_lower):
                logger.info(f"Detected Elaborator Tool pattern: {pattern}")
                return ToolType.ELABORATOR

        # Default to retriever
        logger.info("Using default Retriever Tool")
        return ToolType.RETRIEVER

    @staticmethod
    def extract_file_filter(query: str) -> Optional[str]:
        """Extract file name from filter queries."""
        for pattern in ToolSelector.FILE_PATTERNS:
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                return match.group(1)
        return None


class RetrieverTool:
    """Agentic_RAG Retriever Tool - performs similarity search and generates answers."""

    def __init__(self, embedding_manager, llm_client, model: str = None):
        """
        Initialize with embedding manager and LLM client.
        """
        self.embedding_manager = embedding_manager
        self.llm_client = llm_client
        # Use provided model or try common alternatives
        self.model = model or self._detect_available_model()
        logger.info(f"RetrieverTool using model: {self.model}")

    def _detect_available_model(self) -> str:
        """Try to detect available model from API endpoint."""
        # Common models in order of preference
        models_to_try = [
            "gpt-4o-mini",
            "gpt-4-turbo",
            "gpt-4",
            "gpt-3.5-turbo",
            "meta-llama/Llama-2-70b-hf",  # Common on Vocareum
        ]

        for model in models_to_try:
            try:
                # Try a simple list call
                response = self.llm_client.models.list()
                logger.info(f"Available models: {response}")
                return model
            except:
                continue

        # Default fallback
        logger.warning("Could not detect model, using gpt-4o-mini as default")
        return "gpt-4o-mini"

    def execute(self, query: str, k: int = 5) -> ToolResult:
        """
        Execute retrieval and answer generation.
        """
        logger.info(f"RetrieverTool executing query: {query[:50]}...")

        # Retrieve relevant chunks
        retrieved_chunks = self.embedding_manager.search(query, k=k)

        if not retrieved_chunks:
            reasoning = "No relevant chunks found in knowledge base"
            return ToolResult(
                tool_used=ToolType.RETRIEVER,
                result="I couldn't find relevant information in the knowledge base.",
                reasoning=reasoning,
                metadata={'chunks_retrieved': 0, 'query': query}
            )

        # Generate answer using LLM
        context = "\n\n".join([
            f"[Source: {c['file_name']}, Page {c['page']}]\n{c['content']}"
            for c in retrieved_chunks
        ])

        try:
            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful assistant. Answer the user's question based on the provided context."
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion: {query}"
                    }
                ],
                temperature=0.7,
                max_tokens=500
            )

            answer = response.choices[0].message.content
            reasoning = f"Retrieved {len(retrieved_chunks)} relevant chunks and generated answer"

            return ToolResult(
                tool_used=ToolType.RETRIEVER,
                result=answer,
                reasoning=reasoning,
                metadata={
                    'chunks_retrieved': len(retrieved_chunks),
                    'query': query,
                    'sources': [c['file_name'] for c in retrieved_chunks],
                    'model': self.model
                }
            )
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return ToolResult(
                tool_used=ToolType.RETRIEVER,
                result=f"Error generating answer: {e}",
                reasoning=str(e),
                metadata={'chunks_retrieved': len(retrieved_chunks), 'error': str(e)}
            )


class FilterTool:
    """Filter Tool - applies metadata-based filtering before retrieval."""

    def __init__(self, embedding_manager, llm_client, model: str = None):
        """
        Initialize with embedding manager and LLM client.
        """
        self.embedding_manager = embedding_manager
        self.llm_client = llm_client
        self.model = model or "gpt-4o-mini"
        logger.info(f"FilterTool using model: {self.model}")

    def execute(self, query: str, k: int = 5) -> ToolResult:
        """
        Execute filter-based retrieval.
        """
        logger.info(f"FilterTool executing query: {query[:50]}...")

        # Extract file filter
        file_name = ToolSelector.extract_file_filter(query)

        if not file_name:
            reasoning = "Could not extract file filter from query"
            return ToolResult(
                tool_used=ToolType.FILTER,
                result="Could not identify which file to search in.",
                reasoning=reasoning,
                metadata={'file_filter': None}
            )

        # Search with metadata filter
        metadata_filter = {'file_name': file_name}
        retrieved_chunks = self.embedding_manager.search(query, k=k, metadata_filter=metadata_filter)

        if not retrieved_chunks:
            reasoning = f"No chunks found in file: {file_name}"
            return ToolResult(
                tool_used=ToolType.FILTER,
                result=f"No relevant information found in {file_name}.",
                reasoning=reasoning,
                metadata={'file_filter': file_name, 'chunks_retrieved': 0}
            )

        # Generate answer using LLM
        context = "\n\n".join([
            f"[Page {c['page']}]\n{c['content']}"
            for c in retrieved_chunks
        ])

        try:
            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": f"You are a helpful assistant. Answer the user's question based on the context from {file_name}."
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion: {query}"
                    }
                ],
                temperature=0.7,
                max_tokens=500
            )

            answer = response.choices[0].message.content
            reasoning = f"Applied file filter '{file_name}', retrieved {len(retrieved_chunks)} chunks"

            return ToolResult(
                tool_used=ToolType.FILTER,
                result=answer,
                reasoning=reasoning,
                metadata={
                    'file_filter': file_name,
                    'chunks_retrieved': len(retrieved_chunks),
                    'query': query,
                    'model': self.model
                }
            )
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return ToolResult(
                tool_used=ToolType.FILTER,
                result=f"Error generating answer: {e}",
                reasoning=str(e),
                metadata={'file_filter': file_name, 'error': str(e)}
            )


class ElaboratorTool:
    """Elaborator Tool - rewrites vague queries for better retrieval."""

    def __init__(self, embedding_manager, llm_client, model: str = None):
        """
        Initialize with embedding manager and LLM client.
        """
        self.embedding_manager = embedding_manager
        self.llm_client = llm_client
        self.model = model or "gpt-4o-mini"
        logger.info(f"ElaboratorTool using model: {self.model}")

    def execute(self, query: str, k: int = 5) -> ToolResult:
        """
        Execute query elaboration and retrieval.
        """
        logger.info(f"ElaboratorTool executing query: {query[:50]}...")

        # Elaborate the query
        try:
            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "Rewrite the following query to be more specific and detailed for better retrieval."
                    },
                    {
                        "role": "user",
                        "content": f"Query: {query}"
                    }
                ],
                temperature=0.7,
                max_tokens=200
            )

            elaborated_query = response.choices[0].message.content
            logger.info(f"Elaborated query: {elaborated_query}")
        except Exception as e:
            logger.error(f"Error elaborating query: {e}")
            elaborated_query = query

        # Retrieve using elaborated query
        retrieved_chunks = self.embedding_manager.search(elaborated_query, k=k)

        if not retrieved_chunks:
            reasoning = "No relevant chunks found after elaboration"
            return ToolResult(
                tool_used=ToolType.ELABORATOR,
                result="I couldn't find relevant information.",
                reasoning=reasoning,
                metadata={'original_query': query, 'elaborated_query': elaborated_query}
            )

        # Generate answer using LLM
        context = "\n\n".join([
            f"[Source: {c['file_name']}, Page {c['page']}]\n{c['content']}"
            for c in retrieved_chunks
        ])

        try:
            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful assistant. Provide a detailed and comprehensive answer."
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion: {query}\n\nProvide a detailed answer."
                    }
                ],
                temperature=0.7,
                max_tokens=800
            )

            answer = response.choices[0].message.content
            reasoning = f"Elaborated query to '{elaborated_query}' and retrieved {len(retrieved_chunks)} chunks"

            return ToolResult(
                tool_used=ToolType.ELABORATOR,
                result=answer,
                reasoning=reasoning,
                metadata={
                    'original_query': query,
                    'elaborated_query': elaborated_query,
                    'chunks_retrieved': len(retrieved_chunks),
                    'sources': [c['file_name'] for c in retrieved_chunks],
                    'model': self.model
                }
            )
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return ToolResult(
                tool_used=ToolType.ELABORATOR,
                result=f"Error generating answer: {e}",
                reasoning=str(e),
                metadata={'error': str(e)}
            )


class ToolRegistry:
    """Registry of all available tools."""

    def __init__(self, embedding_manager, llm_client, model: str = None):
        """Initialize tool registry."""
        # Use provided model or default to gpt-4o-mini (more likely to be available)
        self.model = model or "gpt-4o-mini"
        logger.info(f"ToolRegistry initialized with model: {self.model}")

        self.tools = {
            ToolType.RETRIEVER: RetrieverTool(embedding_manager, llm_client, self.model),
            ToolType.FILTER: FilterTool(embedding_manager, llm_client, self.model),
            ToolType.ELABORATOR: ElaboratorTool(embedding_manager, llm_client, self.model)
        }

    def execute_tool(self, tool_type: ToolType, query: str, k: int = 5) -> ToolResult:
        """Execute specified tool."""
        if tool_type not in self.tools:
            logger.error(f"Tool {tool_type} not found")
            return ToolResult(
                tool_used=tool_type,
                result="Tool not found",
                reasoning="Requested tool is not available",
                metadata={}
            )

        return self.tools[tool_type].execute(query, k=k)
