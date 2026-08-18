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
        r'\b(carefully|detailed|thoroughly|comprehensive|in-depth|extensive|briefly)\b',
        r'please\s+(explain|elaborate|describe)',
        r'(more|further)\s+(details|information|explanation)',
        # references a list/items from a prior answer, e.g. "explain all listed/above/below topics"
        r'explain\s+(all|these|those|the)\b.*\b(listed|mentioned|above|below)\b',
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


_SYSTEM_PROMPT = (
    "You are a document assistant. Answer the user's question "
    "ONLY using the provided context from their uploaded documents. "
    "You may use the conversation history to understand follow-up questions and references like "
    "'that', 'it', 'tell me more', 'continue', 'elaborate on point 2', etc. "
    "If the answer is not present in the context, respond with: "
    "'I could not find information about this in your uploaded documents.' "
    "Do NOT use your general training knowledge. Do NOT speculate."
)

MAX_HISTORY_TURNS = 1  # only the immediately preceding turn — bounds token cost on follow-ups

# Patterns that indicate a query references something said before.
# Only when these are detected do we inject history — saves tokens on standalone questions.
_FOLLOWUP_PATTERNS = re.compile(
    r'\b(that|this|it|they|those|these|above|below|previous|last|earlier|listed|mentioned)\b'
    r'|tell me more|more about|elaborate|continue|go on|what else'
    r'|also|additionally|another|follow.?up|regarding (the|your|that)'
    r'|based on (your|the|that)|expand on|give (me )?more|explain (further|more)',
    re.IGNORECASE,
)


def _is_followup(query: str) -> bool:
    return bool(_FOLLOWUP_PATTERNS.search(query))


def _extract_answer(response) -> str:
    """Reasoning models (e.g. gpt-oss) can spend their whole token budget on
    internal reasoning and return empty content if max_tokens is too tight
    for the prompt's complexity — surface that instead of a silent blank."""
    choice = response.choices[0]
    content = (choice.message.content or "").strip()
    if not content:
        logger.warning(f"Model returned empty content (finish_reason={choice.finish_reason})")
        return (
            "The model didn't return an answer for this query — it may have run out of "
            "response budget on a complex prompt. Try rephrasing more concisely, or ask again."
        )
    return content


def _build_messages(system: str, context: str, query: str, history: list) -> list:
    """
    Build the LLM messages list.
    History is only injected when the query looks like a follow-up —
    standalone questions get no history overhead, saving tokens on every
    independent question.
    """
    messages = [{"role": "system", "content": system}]

    if history and _is_followup(query):
        # Only include the most recent turns needed to resolve the reference
        for turn in history[-MAX_HISTORY_TURNS:]:
            messages.append({"role": "user", "content": turn["query"]})
            # Truncate long answers to keep history compact
            messages.append({"role": "assistant", "content": turn["answer"][:400]})

    messages.append({
        "role": "user",
        "content": f"Context from uploaded documents:\n{context}\n\nQuestion: {query}",
    })
    return messages


class RetrieverTool:
    """Agentic_RAG Retriever Tool - performs similarity search and generates answers."""

    def __init__(self, embedding_manager, llm_client, model: str = None):
        self.embedding_manager = embedding_manager
        self.llm_client = llm_client
        self.model = model or "openai/gpt-oss-20b"
        logger.info(f"RetrieverTool using model: {self.model}")

    def execute(self, query: str, k: int = 5, history: list = None, model: str = None) -> ToolResult:
        logger.info(f"RetrieverTool executing query: {query[:50]}...")
        history = history or []
        model = model or self.model

        retrieved_chunks = self.embedding_manager.search(query, k=k)

        if not retrieved_chunks:
            return ToolResult(
                tool_used=ToolType.RETRIEVER,
                result="I could not find information about this in your uploaded documents.",
                reasoning="No relevant chunks found in knowledge base",
                metadata={'chunks_retrieved': 0, 'query': query}
            )

        context = "\n\n".join([
            f"[Source: {c['file_name']}, Page {c['page']}]\n{c['content']}"
            for c in retrieved_chunks
        ])

        try:
            response = self.llm_client.chat.completions.create(
                model=model,
                messages=_build_messages(_SYSTEM_PROMPT, context, query, history),
                temperature=0.7,
                max_tokens=1024
            )

            answer = _extract_answer(response)
            reasoning = f"Retrieved {len(retrieved_chunks)} relevant chunks and generated answer"

            return ToolResult(
                tool_used=ToolType.RETRIEVER,
                result=answer,
                reasoning=reasoning,
                metadata={
                    'chunks_retrieved': len(retrieved_chunks),
                    'query': query,
                    'sources': [c['file_name'] for c in retrieved_chunks],
                    'model': model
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
        self.model = model or "openai/gpt-oss-20b"
        logger.info(f"FilterTool using model: {self.model}")

    def execute(self, query: str, k: int = 5, history: list = None, model: str = None) -> ToolResult:
        logger.info(f"FilterTool executing query: {query[:50]}...")
        history = history or []
        model = model or self.model

        file_name = ToolSelector.extract_file_filter(query)

        if not file_name:
            return ToolResult(
                tool_used=ToolType.FILTER,
                result="Could not identify which file to search in.",
                reasoning="Could not extract file filter from query",
                metadata={'file_filter': None}
            )

        metadata_filter = {'file_name': file_name}
        retrieved_chunks = self.embedding_manager.search(query, k=k, metadata_filter=metadata_filter)

        if not retrieved_chunks:
            return ToolResult(
                tool_used=ToolType.FILTER,
                result=f"I could not find information about this in {file_name}.",
                reasoning=f"No chunks found in file: {file_name}",
                metadata={'file_filter': file_name, 'chunks_retrieved': 0}
            )

        context = "\n\n".join([
            f"[Page {c['page']}]\n{c['content']}"
            for c in retrieved_chunks
        ])

        system = (
            f"You are a document assistant. Answer the user's question "
            f"ONLY using the provided context from '{file_name}'. "
            "You may use the conversation history to understand follow-up references. "
            "If the answer is not present in the context, respond with: "
            "'I could not find information about this in your uploaded documents.' "
            "Do NOT use your general training knowledge. Do NOT speculate."
        )

        try:
            response = self.llm_client.chat.completions.create(
                model=model,
                messages=_build_messages(system, context, query, history),
                temperature=0.7,
                max_tokens=1024
            )

            answer = _extract_answer(response)
            reasoning = f"Applied file filter '{file_name}', retrieved {len(retrieved_chunks)} chunks"

            return ToolResult(
                tool_used=ToolType.FILTER,
                result=answer,
                reasoning=reasoning,
                metadata={
                    'file_filter': file_name,
                    'chunks_retrieved': len(retrieved_chunks),
                    'query': query,
                    'model': model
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
        self.model = model or "openai/gpt-oss-20b"
        logger.info(f"ElaboratorTool using model: {self.model}")

    def execute(self, query: str, k: int = 5, history: list = None, model: str = None) -> ToolResult:
        logger.info(f"ElaboratorTool executing query: {query[:50]}...")
        history = history or []
        model = model or self.model

        # Only use history to rewrite the query if it's actually a follow-up
        history_context = ""
        if history and _is_followup(query):
            last = history[-1]
            history_context = f"\nPrevious question: {last['query']}\nPrevious answer summary: {last['answer'][:200]}\n"

        try:
            response = self.llm_client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "Rewrite the following query to be more specific and detailed for better document retrieval. If it references a previous answer, incorporate that context."
                    },
                    {
                        "role": "user",
                        "content": f"{history_context}Query to rewrite: {query}"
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

        retrieved_chunks = self.embedding_manager.search(elaborated_query, k=k)

        if not retrieved_chunks:
            return ToolResult(
                tool_used=ToolType.ELABORATOR,
                result="I could not find information about this in your uploaded documents.",
                reasoning="No relevant chunks found after elaboration",
                metadata={'original_query': query, 'elaborated_query': elaborated_query}
            )

        context = "\n\n".join([
            f"[Source: {c['file_name']}, Page {c['page']}]\n{c['content']}"
            for c in retrieved_chunks
        ])

        system = (
            "You are a document assistant. Provide a detailed and comprehensive answer "
            "ONLY using the provided context from the user's uploaded documents. "
            "You may use the conversation history to understand follow-up references. "
            "If the answer is not present in the context, respond with: "
            "'I could not find information about this in your uploaded documents.' "
            "Do NOT use your general training knowledge. Do NOT speculate."
        )

        try:
            response = self.llm_client.chat.completions.create(
                model=model,
                messages=_build_messages(system, context, query, history),
                temperature=0.7,
                max_tokens=1500
            )

            answer = _extract_answer(response)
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
                    'model': model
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
        self.model = model or "openai/gpt-oss-20b"
        logger.info(f"ToolRegistry initialized with model: {self.model}")

        self.tools = {
            ToolType.RETRIEVER: RetrieverTool(embedding_manager, llm_client, self.model),
            ToolType.FILTER: FilterTool(embedding_manager, llm_client, self.model),
            ToolType.ELABORATOR: ElaboratorTool(embedding_manager, llm_client, self.model)
        }

    def execute_tool(self, tool_type: ToolType, query: str, k: int = 5, history: list = None, model: str = None) -> ToolResult:
        """Execute specified tool. `model`, if given, overrides the registry's default for this call."""
        if tool_type not in self.tools:
            logger.error(f"Tool {tool_type} not found")
            return ToolResult(
                tool_used=tool_type,
                result="Tool not found",
                reasoning="Requested tool is not available",
                metadata={}
            )

        return self.tools[tool_type].execute(query, k=k, history=history or [], model=model)
