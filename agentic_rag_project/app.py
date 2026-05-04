import streamlit as st
import logging
import os
import json
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/rag_system.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Import custom modules
from loader import DocumentLoader
from chunking import ChunkingManager, ChunkingStrategy
from embeddings import EmbeddingManager
from tools import ToolSelector, ToolRegistry
from agent import AgenticRAGEngine
from guardrails import SafetyGuardrails, GuardrailMonitor

# Create logs directory
Path("logs").mkdir(exist_ok=True)

# Page config
st.set_page_config(
    page_title="Agentic Agentic_RAG System",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🤖 Agentic Agentic_RAG System")
st.markdown("**Production-Grade Retrieval-Augmented Generation with Agent-Based Tool Selection**")

# Initialize session state
if 'documents' not in st.session_state:
    st.session_state.documents = []
if 'chunks' not in st.session_state:
    st.session_state.chunks = []
if 'embedding_manager' not in st.session_state:
    st.session_state.embedding_manager = None
if 'agent' not in st.session_state:
    st.session_state.agent = None
if 'api_key_set' not in st.session_state:
    st.session_state.api_key_set = False

# Sidebar for configuration
with st.sidebar:
    st.header("⚙️ Configuration")

    st.divider()

    # Chunking strategy
    st.subheader("Chunking Strategy")
    strategy = st.selectbox(
        "Select Strategy",
        [s.value for s in ChunkingStrategy],
        key="chunking_strategy"
    )

    chunk_size = st.slider("Chunk Size (words)", 256, 1024, 512, key="chunk_size")
    overlap = st.slider("Overlap (words)", 0, 200, 50, key="overlap")

    st.divider()

    # Retrieval
    st.subheader("Retrieval")
    k_results = st.slider("Number of Results (k)", 3, 20, 5, key="k_results")

    st.divider()

    # Info
    st.subheader("ℹ️ System Info")
    st.info(
        f"""
        - **Documents Loaded**: {len(st.session_state.documents)}
        - **Chunks Created**: {len(st.session_state.chunks)}
        - **Embedding Manager**: {'✅ Ready' if st.session_state.embedding_manager else '❌ Not Ready'}
        - **Agent**: {'✅ Ready' if st.session_state.agent else '❌ Not Ready'}
        """
    )

# Main tabs
tab1, tab2, tab3, tab4 = st.tabs(
    ["📂 Data Setup", "✂️ Chunking", "🤖 Agentic Agentic_RAG", "📊 Logs & Monitor"]
)

# ============================================================================
# TAB 1: Data Setup
# ============================================================================
with tab1:
    st.header("📂 Data Setup & Document Loading")

    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Load Documents")
        if st.button("🔄 Load Documents from /data"):
            with st.spinner("Loading documents..."):
                st.session_state.documents = DocumentLoader.load_documents("data")
                if st.session_state.documents:
                    st.success(f"✅ Loaded {len(st.session_state.documents)} documents")
                else:
                    st.warning("⚠️ No documents found in /data folder")

    with col2:
        if st.button("📝 Create Sample Data"):
            # Create sample documents
            Path("data").mkdir(exist_ok=True)

            sample_docs = {
                "machine_learning.txt": """
Machine Learning Fundamentals

Machine learning is a subset of artificial intelligence that enables systems to learn and improve from experience without being explicitly programmed. There are three main types:

1. Supervised Learning: Learning from labeled data to predict outcomes
2. Unsupervised Learning: Finding patterns in unlabeled data
3. Reinforcement Learning: Learning through interaction and rewards

Key Algorithms:
- Linear Regression: For continuous predictions
- Logistic Regression: For binary classification
- Decision Trees: For interpretable decisions
- Neural Networks: For complex pattern recognition
- Support Vector Machines: For classification

Applications:
- Image Recognition
- Natural Language Processing
- Recommendation Systems
- Anomaly Detection
                """,

                "deep_learning.txt": """
Deep Learning and Neural Networks

Deep learning uses artificial neural networks with multiple layers (deep architectures) to learn representations of data.

Architecture Types:
1. Convolutional Neural Networks (CNN): For image and vision tasks
2. Recurrent Neural Networks (RNN): For sequential data
3. Transformers: For attention-based learning
4. Autoencoders: For unsupervised learning

Training Process:
- Forward Pass: Data flows through network
- Loss Calculation: Measure prediction error
- Backpropagation: Compute gradients
- Weight Updates: Optimize parameters

Recent Breakthroughs:
- GPT Models: Transformer-based language models
- Vision Transformers: Attention for images
- Diffusion Models: Generative modeling
                """,

                "nlp.txt": """
Natural Language Processing

NLP enables computers to understand, interpret, and generate human language.

Key Tasks:
1. Tokenization: Breaking text into words/subwords
2. Named Entity Recognition: Identifying entities
3. Sentiment Analysis: Determining emotional tone
4. Machine Translation: Translating between languages
5. Question Answering: Finding answers to questions
6. Text Summarization: Condensing documents

Techniques:
- Bag of Words: Simple word frequency models
- Word Embeddings: Word2Vec, GloVe, FastText
- Transformers: BERT, GPT, T5
- Large Language Models: GPT-3, Claude, Llama

Applications:
- Chatbots and Virtual Assistants
- Email Filtering
- Voice Assistants
- Content Recommendation
                """,

                "rag_systems.txt": """
Retrieval-Augmented Generation (Agentic_RAG)

Agentic_RAG combines retrieval and generation for knowledge-grounded AI systems.

Components:
1. Document Storage: Vector databases or FAISS
2. Retrieval: Finding relevant documents
3. Ranking: Scoring relevance
4. Generation: Creating answers from context

Benefits:
- More accurate answers with source attribution
- Reduced hallucination
- Access to external knowledge
- Explainability

Architecture:
- Embedding Model: Converts text to vectors
- Vector Store: Stores and retrieves embeddings
- Language Model: Generates responses
- Ranking Component: Orders results by relevance

Use Cases:
- Question Answering Systems
- Document Search
- Customer Support
- Research Assistance
                """,

                "guardrails.txt": """
AI Safety and Guardrails

Guardrails are mechanisms to ensure AI systems operate safely and ethically.

Types of Guardrails:
1. Input Validation: Filter harmful prompts
2. Output Filtering: Redact sensitive information
3. Rate Limiting: Prevent abuse
4. Monitoring: Track unusual behavior
5. Explainability: Show reasoning

Safety Considerations:
- Bias Detection: Identify unfair patterns
- Toxicity Filtering: Remove harmful content
- Copyright Protection: Respect intellectual property
- Privacy: Protect personal information

Best Practices:
- Regular auditing and testing
- Clear usage policies
- Transparency about limitations
- Continuous monitoring
                """,

                "embeddings.txt": """
Embeddings and Vector Representations

Embeddings are numerical representations of text, images, or other data.

Types:
1. Word Embeddings: Word2Vec, GloVe
2. Sentence Embeddings: SentenceTransformers
3. Document Embeddings: Doc2Vec, BERT
4. Image Embeddings: CLIP, Vision Transformers

Properties:
- Semantic Similarity: Similar meaning = nearby vectors
- Dimensionality: Typically 384-1536 dimensions
- Transferability: Works across domains
- Interpretability: Hidden representations

Applications:
- Semantic Search
- Clustering
- Classification
- Similarity Matching
- Recommendation Systems

Vector Databases:
- FAISS: Facebook's similarity search
- Pinecone: Cloud vector database
- Milvus: Open-source vector DB
- Weaviate: Vector search engine
                """
            }

            for filename, content in sample_docs.items():
                with open(f"data/{filename}", "w") as f:
                    f.write(content)

            st.success("✅ Sample documents created in /data folder")
            st.info("Click 'Load Documents from /data' to load them")

    # Display loaded documents
    if st.session_state.documents:
        st.divider()
        st.subheader("📋 Loaded Documents")

        file_stats = DocumentLoader.get_file_stats(st.session_state.documents)

        # Stats columns
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Files", file_stats['total_files'])
        col2.metric("Total Words", file_stats['total_words'])
        col3.metric("Total Chunks (before processing)", len(st.session_state.documents))

        # File breakdown
        st.write("**File Breakdown:**")
        file_df = []
        for filename, stats in file_stats['file_breakdown'].items():
            file_df.append({
                "File": filename,
                "Words": stats['word_count'],
                "Pages": stats['pages']
            })
        st.dataframe(file_df, use_container_width=True)

        # Preview
        if st.checkbox("👁️ Preview Document Content"):
            selected_file = st.selectbox(
                "Select document",
                [doc['file_name'] for doc in st.session_state.documents]
            )

            preview_doc = next(
                (d for d in st.session_state.documents if d['file_name'] == selected_file),
                None
            )

            if preview_doc:
                st.text_area(
                    f"Content: {selected_file}",
                    value=preview_doc['content'][:1000] + "...",
                    height=300,
                    disabled=True
                )

# ============================================================================
# TAB 2: Chunking
# ============================================================================
with tab2:
    st.header("✂️ Document Chunking")

    if not st.session_state.documents:
        st.warning("⚠️ Load documents first in 'Data Setup' tab")
    else:
        col1, col2 = st.columns([2, 1])

        with col1:
            if st.button("🔪 Create Chunks"):
                with st.spinner("Creating chunks..."):
                    strategy_enum = ChunkingStrategy[strategy.upper()]
                    st.session_state.chunks = ChunkingManager.chunk_documents(
                        st.session_state.documents,
                        strategy=strategy_enum,
                        chunk_size=chunk_size,
                        overlap=overlap
                    )
                    st.success(f"✅ Created {len(st.session_state.chunks)} chunks")

        with col2:
            if st.button("🔄 Rebuild Vector Index"):
                if not st.session_state.chunks:
                    st.error("❌ Create chunks first")
                else:
                    with st.spinner("Building vector index..."):
                        try:
                            api_key = os.environ.get("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY", None)
                            base_url = os.environ.get("OPENAI_BASE_URL") or st.secrets.get("OPENAI_BASE_URL", None)

                            em = EmbeddingManager(api_key=api_key, base_url=base_url)
                            em.build_index(st.session_state.chunks)
                            st.session_state.embedding_manager = em

                            # Initialize agent with same credentials
                            try:
                                from openai import OpenAI

                                llm_client = OpenAI(api_key=api_key, base_url=base_url)
                                # Try different models - change if needed
                                model_to_use = "gpt-4o-mini"
                                model_to_use = os.environ.get("LLM_MODEL_NAME") or model_to_use
                                tool_registry = ToolRegistry(em, llm_client, model=model_to_use)
                                st.session_state.agent = AgenticRAGEngine(tool_registry)
                                st.success(f"✅ Vector index built and agent ready (Model: {model_to_use})")
                            except Exception as e:
                                st.error(f"Failed to initialize agent: {e}")
                                logger.error(f"Agent initialization error: {e}")

                        except Exception as e:
                            st.error(f"❌ Error: {e}")
                            logger.error(f"Embedding error: {e}")

        if st.session_state.chunks:
            st.divider()
            st.subheader("📊 Chunking Statistics")

            chunk_stats = ChunkingManager.get_chunking_stats(st.session_state.chunks)

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Total Chunks", chunk_stats['total_chunks'])
            col2.metric("Avg Chunk Size", f"{chunk_stats['avg_chunk_size']} words")
            col3.metric("Min Size", f"{chunk_stats['min_chunk_size']} words")
            col4.metric("Max Size", f"{chunk_stats['max_chunk_size']} words")

            # Preview chunks
            if st.checkbox("👁️ Preview Chunks"):
                chunk_index = st.slider(
                    "Select chunk",
                    0,
                    len(st.session_state.chunks) - 1,
                    key="chunk_preview"
                )

                chunk = st.session_state.chunks[chunk_index]
                st.write(f"**Chunk ID**: {chunk['chunk_id']}")
                st.write(f"**File**: {chunk['file_name']}")
                st.write(f"**Words**: {chunk['word_count']}")
                st.text_area("Content", value=chunk['content'], height=250, disabled=True)

# ============================================================================
# TAB 3: Agentic Agentic_RAG Interface
# ============================================================================
with tab3:
    st.header("🤖 Agentic Agentic_RAG Interface")

    if not st.session_state.agent:
        st.warning("⚠️ Complete setup in previous tabs first")
        st.info("Steps: Load Data → Create Chunks → Build Index")
    else:
        # Get embedding stats
        if st.session_state.embedding_manager:
            emb_stats = st.session_state.embedding_manager.get_embedding_stats()

            col1, col2, col3 = st.columns(3)
            col1.metric("Indexed Chunks", emb_stats['indexed_chunks'])
            col2.metric("Embedding Dimension", emb_stats['index_dimension'])
            col3.metric("Model", emb_stats['model'])

        st.divider()

        # Query input
        st.subheader("💬 Ask a Question")

        query = st.text_area(
            "Your Question:",
            placeholder="E.g., 'Explain machine learning' or 'from machine_learning.txt what is supervised learning?' or 'Please explain in detail about neural networks'",
            height=100
        )

        col1, col2, col3 = st.columns(3)

        submit_button = col1.button("🔍 Submit Query", use_container_width=True)
        clear_button = col2.button("🗑️ Clear", use_container_width=True)

        if clear_button:
            st.rerun()

        if submit_button and query:
            with st.spinner("Processing query..."):
                try:
                    response = st.session_state.agent.process_query(query, k=k_results)

                    # Display results
                    st.divider()
                    st.subheader("📤 Response")

                    # Tool used
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Tool Used", response.tool_used.upper())
                    col2.metric("Execution Time", f"{response.execution_time_ms}ms")
                    col3.metric(
                        "Safety Check",
                        "✅ PASSED" if response.guardrail_check else "❌ FAILED",
                        delta="Safe" if response.guardrail_check else "Unsafe"
                    )

                    # Tool reasoning
                    st.write("**Tool Reasoning:**")
                    st.info(response.tool_reasoning)

                    # Safety violations
                    if not response.guardrail_check:
                        st.warning("⚠️ Safety Guardrail Triggered!")
                        for violation in response.guardrail_violations:
                            st.write(f"- {violation}")

                    # Answer
                    st.write("**Answer:**")
                    st.success(response.answer)

                    # Metadata
                    if st.checkbox("📋 Show Metadata"):
                        st.json(response.metadata)

                    # Save to log
                    logger.info(f"Query: {query} | Tool: {response.tool_used} | Time: {response.execution_time_ms}ms")

                except Exception as e:
                    st.error(f"Error processing query: {e}")
                    logger.error(f"Query error: {e}")

        # Sample queries
        st.divider()
        st.subheader("💡 Sample Queries to Try")

        sample_queries = [
            "What is machine learning?",
            "from machine_learning.txt what is supervised learning?",
            "Please explain neural networks in detail",
            "What are embeddings and how are they used?",
            "file: deep_learning.txt describe CNNs",
            "Carefully elaborate on the differences between supervised and unsupervised learning",
            "What is Agentic_RAG and how does it work?"
        ]

        cols = st.columns(2)
        for i, sample_query in enumerate(sample_queries):
            if cols[i % 2].button(sample_query, key=f"sample_{i}"):
                st.session_state.sample_query = sample_query
                st.rerun()

# ============================================================================
# TAB 4: Logs & Safety Monitor
# ============================================================================
with tab4:
    st.header("📊 Logs & Safety Monitor")

    if not st.session_state.agent:
        st.info("ℹ️ Logs will appear here after you run queries")
    else:
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("📈 Agent Statistics")
            stats = st.session_state.agent.get_statistics()

            st.metric("Total Queries", stats['total_queries'])
            st.metric("Avg Execution Time", f"{stats['avg_execution_time_ms']}ms")
            st.metric("Guardrail Violations", stats['guardrail_violations'])

            # Tool usage
            st.write("**Tool Usage Distribution:**")
            if stats['tool_usage']:
                tool_usage_df = [
                    {"Tool": tool, "Count": count}
                    for tool, count in stats['tool_usage'].items()
                ]
                st.dataframe(tool_usage_df, use_container_width=True)

        with col2:
            st.subheader("🛡️ Safety Guardrails")
            guardrail_summary = stats['guardrail_monitor_summary']

            st.metric("Total Checks", guardrail_summary['total_checks'])
            st.metric("Total Violations", guardrail_summary['total_violations'])

            if guardrail_summary['violations']:
                st.write("**Violations Detected:**")
                for v in guardrail_summary['violations']:
                    st.warning(f"Check #{v['check_number']}: {', '.join(v['violations'])}")

        st.divider()

        # Conversation history
        if st.session_state.agent.conversation_history:
            st.subheader("💬 Conversation History")

            if st.button("📥 Download as JSON"):
                json_str = json.dumps(st.session_state.agent.conversation_history, indent=2)
                st.download_button(
                    label="Download JSON",
                    data=json_str,
                    file_name=f"conversation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )

            for i, response in enumerate(st.session_state.agent.conversation_history):
                with st.expander(f"Query {i + 1}: {response['query'][:50]}..."):
                    col1, col2, col3 = st.columns(3)
                    col1.write(f"**Tool**: {response['tool_used']}")
                    col2.write(f"**Time**: {response['execution_time_ms']}ms")
                    col3.write(f"**Safe**: {'✅' if response['guardrail_check'] else '❌'}")

                    st.write("**Reasoning**:", response['tool_reasoning'])
                    st.write("**Answer**:", response['answer'][:300] + "...")

        # Logs file
        st.divider()
        st.subheader("📝 System Logs")

        if os.path.exists("logs/rag_system.log"):
            with open("logs/rag_system.log", "r") as f:
                logs = f.read()

            st.text_area(
                "Latest Logs:",
                value=logs[-2000:] if len(logs) > 2000 else logs,
                height=300,
                disabled=True
            )

            if st.button("📥 Download Logs"):
                st.download_button(
                    label="Download Log File",
                    data=logs,
                    file_name=f"rag_system_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
                    mime="text/plain"
                )

st.divider()
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center'>
    <p>🤖 Agentic Agentic_RAG System | Production-Grade Implementation</p>
    <p>Built with Streamlit, FAISS, OpenAI, and Python</p>
    </div>
    """,
    unsafe_allow_html=True
)
