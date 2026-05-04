# Agentic RAG System with Tool-Based Reasoning, Guardrails, and Monitoring

A production-style Retrieval-Augmented Generation (RAG) system with an agentic pipeline, tool-based reasoning, safety guardrails, FAISS vector store persistence, and a Streamlit UI that exposes the full reasoning workflow.

This repository contains a modular Python project that demonstrates:

- Dynamic document ingestion (.txt, .md, .pdf)
- Configurable chunking strategies (recursive, paragraph, fixed-size)
- Embedding with OpenAI text-embedding-3-small and a FAISS vector store
- Agentic tool orchestration (Retriever, Filter, Elaborator)
- Rule-based safety guardrails
- Observability: logs and a Streamlit UI with transparent reasoning

---

Checklist (what this README covers)
- [x] Setup and installation instructions (macOS / zsh)
- [x] Configuration for OpenAI API key and base URL (handles hosted OpenAI endpoints)
- [x] How to run the Streamlit app
- [x] How to add documents / create chunks / rebuild index
- [x] Explanation of tools and agent decision flow
- [x] Troubleshooting for errors you've reported (No documents found, proxies error, PyPDF2, model errors, guardrail keys)
- [x] Sample queries and expected behaviour
- [x] Suggested improvements and production notes

---

Project layout

```
RAG/
├── agentic_rag_project/
│   ├── app.py                # Streamlit app (UI + orchestration)
│   ├── agent.py              # Agentic pipeline and tool router
│   ├── chunking.py           # Chunking implementations
│   ├── embeddings.py         # Embedding client + FAISS index management
│   ├── guardrails.py         # Rule-based safety checks
│   ├── loader.py             # File loading & metadata extraction
│   ├── tools.py              # Retriever / Filter / Elaborator tools
│   ├── data/                 # Sample documents used by the app
│   ├── vector_store/         # Persisted FAISS index files
│   └── logs/                 # Application logs
├── requirements.txt
└── README.md
```

High-level architecture
- Loader reads documents, extracts metadata (file_name, page for PDFs, chunk_id)
- Chunker creates chunks using one of configurable strategies (recursive, paragraph, fixed)
- Embeddings module embeds chunks and persists vectors into a FAISS index
- Agent uses a small set of tools to decide how to handle a query: Retriever, Filter, Elaborator
- Guardrails run before/after generation and can abort responses containing banned keywords
- Streamlit UI provides 4 tabs: Data Setup, Chunking, Agentic RAG, Logs & Safety Monitor

---

Quick start (recommended)

1) Create a Python 3.9+ virtual environment (zsh/macOS):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

2) Update `requirements.txt` if needed (see notes below). Then install dependencies:

```bash
pip install -r requirements.txt
```

3) Configure OpenAI API access

This project supports using a self-hosted OpenAI-compatible endpoint or the official OpenAI API. You can configure the client one of three ways. Set environment variables (recommended) in zsh:

```bash
export OPENAI_API_KEY="API_KEY_HERE"
export OPENAI_BASE_URL="URL_LINK_HERE"
export LLM_MODEL_NAME="gpt-4o-mini"  # or another model your host supports
```

Or set Streamlit secrets in `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "API_KEY_HERE"
OPENAI_BASE_URL = "URL_LINK_HERE"
```

Important note about the OpenAI Python client and 'proxies' error
- Newer `openai` package versions (v2.x) expose a different client (`openai.OpenAI(...)`) and do not accept a `proxies` init arg. If you get this error:

```
TypeError: __init__() got an unexpected keyword argument 'proxies'
```

then do one of the following:
- Edit `agentic_rag_project/embeddings.py` and remove any `proxies=` parameter passed into the OpenAI client constructor. Use:

```py
# for openai v2.x
from openai import OpenAI
client = OpenAI(api_key=os.environ.get('OPENAI_API_KEY'), base_url=os.environ.get('OPENAI_BASE_URL'))
```

or

```py
# for classic openai package usage (1.x style)
import openai
openai.api_key = os.environ.get('OPENAI_API_KEY')
openai.api_base = os.environ.get('OPENAI_BASE_URL')
```

- Alternatively, pin `openai` to a version compatible with the code (but updating code is preferred).

4) Start the Streamlit app

```bash
cd /Users/shunnya/PycharmProjects/Agentic_RAG
streamlit run agentic_rag_project/app.py
```

Open the local URL Streamlit prints (usually http://localhost:8501).

---

How to use the app (tab-by-tab)

Tab 1 — Data Setup
- Click `Create Sample Data` to copy sample files from `agentic_rag_project/data/` into the app data folder (the repo already contains sample topics: machine_learning.txt, nlp.txt, etc.). If you see "⚠️ No documents found in /data folder":
  - Make sure the app's working directory is the project root (where `agentic_rag_project/data` exists).
  - Verify files exist in `agentic_rag_project/data/` and have readable extensions (.txt, .md, .pdf).
  - The loader scans `agentic_rag_project/data/` — if you have placed files somewhere else, update the path in `loader.py` or copy files into the data folder.
- The UI will show loaded files and word counts per file.

Tab 2 — Chunking
- Select a chunking strategy:
  - Recursive: splits by sentence/semantic boundaries with overlaps
  - Paragraph-based: splits on blank lines
  - Fixed-size: split into fixed token/word chunks
- Configure chunk size and overlap, then click `Create Chunks`.
- Preview sample chunks and metadata (file_name, chunk_id, page).

If you get zero chunks:
- Confirm the loader found files first (Tab 1).
- Open `agentic_rag_project/chunking.py` and verify the splitting logic applies to the loaded text. Some small files or extremely short paragraphs may result in very few chunks.

Tab 3 — Agentic RAG Interface
- Enter a query and click `Run`.
- The agent will choose one tool depending on the query:
  - RETRIEVER tool: used for normal queries (default)
  - FILTER tool: used when the query includes `file:` or `from <filename>` (file-scoped queries). File names must match exactly the `file_name` metadata shown in Tab 1 (including extension). E.g. `from machine_learning.txt what is supervised learning?`.
  - ELABORATOR tool: used when the query includes qualifiers like `carefully`, `detailed`, `thoroughly`, `explain in detail` — the tool rewrites/expands the query before retrieval.

The UI shows:
- Tool selected and the reason for selection
- Retrieved chunks and metadata
- Final answer
- Full reasoning trace

Common issue: "No chunks found in file: neural"
- The Filter tool parses a filename token from the query. If you write `from neural what is...` it will look for a file literally named `neural` (no extension). Use the exact file name shown in Tab 1, e.g., `from machine_learning.txt what is supervised learning` or update the Filter tool to accept partial matches (code change in `tools.py`).

Tab 4 — Logs & Safety Monitor
- Shows app logs (`agentic_rag_project/logs/rag_system.log`) and guardrail triggers.
- Guardrail summary is built from events the app collects. If you see a KeyError like `guardrail_monitor_summary` or an AttributeError for `get_statistics`:
  - These indicate mismatch between `app.py` and `agent` implementation (the app expects an agent method that returns statistics). Either:
    - Update `agent.py` to implement `get_statistics()` and to populate the `guardrail_monitor_summary` key in the returned stats dict, or
    - Edit `app.py` to check for keys safely, e.g. `stats.get('guardrail_monitor_summary')`.

---

Guardrails (safety)
- The project uses a simple rule-based guardrail: any of the banned keywords triggers an abort.

```py
banned_keywords = ["confidential", "secret", "classified"]
```

- Guardrails run both on user queries and generated outputs. If triggered, the app will stop generation and show:

```
Output generation stopped due to policy violation (guardrail triggered)
```

If you see guardrail-related KeyError in the logs, make sure the guardrail event aggregation code writes and reads consistent keys in the statistics object.

---

Embeddings, models, and invalid model errors
- For embeddings this project uses `text-embedding-3-small` (OpenAI). Make sure your endpoint supports that model.
- If you get an error like:

```
Error code: 400 - {'error': {'message': 'Invalid Model. Policy does not include gpt-3.5-turbo'}}
```

your OpenAI-compatible host (e.g., Vocareum) may not allow certain chat/completion models. Two approaches:
1. Use only embedding calls (text-embedding-3-small) and ensure the model name is supported by your host,
2. Configure the LLM model name(s) used for generation in `agentic_rag_project/agent.py` / `app.py` to one that your deployment allows. Contact your host admin or check the host docs for available model names.

If you use the OpenAI Python SDK v2.x, construct the client as shown above and pass model names that the host supports.

---

Logging & monitoring
- Logs are written to `agentic_rag_project/logs/rag_system.log`.
- The app logs tool usage, response times, guardrail triggers, and high-level events.
- You can increase logging verbosity in `agentic_rag_project/app.py` or `agentic_rag_project/agent.py`.

---

Sample queries and expected tool selection

1. Normal question (Retriever)
```
Q: What is supervised learning?
Tool: RETRIEVER
Reason: Generic knowledge query
```

2. File-scoped question (Filter)
```
Q: from machine_learning.txt what is supervised learning?
Tool: FILTER -> RETRIEVER (filter matches file_name metadata)
Reason: Query explicitly constrained to a file
```

3. Elaborate / detailed request (Elaborator)
```
Q: Please carefully explain neural networks in detail
Tool: ELABORATOR -> RETRIEVER
Reason: Query contains qualifiers like 'carefully' and 'in detail' so the elaborator rewrites
```

Notes on the Filter behavior: file names are checked against the metadata's `file_name`. If the filter fails with "No chunks found in file: neural", check that the file exists and use the exact name including extension (e.g., `neural_networks.txt` or `machine_learning.txt`).

---

Troubleshooting specific errors you reported

1) "⚠️ No documents found in /data folder" and loader logged "Loaded 0 documents from 0 files"
- Ensure sample files are present in `agentic_rag_project/data/`.
- Confirm the loader path in `loader.py` points to the right directory relative to the app's working directory.
- Check file permissions.

2) "init() got an unexpected keyword argument 'proxies'"
- Remove the `proxies` argument passed to the OpenAI client in `embeddings.py` or update to the correct constructor for the openai client version installed. See the Configuration section above.

3) "Set OpenAI API Key first" even though key is hard-coded
- The app checks environment/st-secrets. Either set the environment variable `OPENAI_API_KEY` (recommended) or edit `embeddings.py` to use your hard-coded key (not recommended for production). Also check `app.py` for logic that refuses to proceed if `st.secrets` or env var is missing.

4) Pip install errors (PyPDF2 / faiss-cpu)
- Adjust `requirements.txt` to use compatible versions as noted above. Use conda for FAISS on macOS if pip wheels are unavailable.

5) "Invalid Model. Policy does not include gpt-3.5-turbo"
- Use model names allowed by your OpenAI-compatible host or remove calls to that model.

6) KeyError: 'guardrail_monitor_summary' or AttributeError: 'AgenticRAGEngine' object has no attribute 'get_statistics'
- These errors mean `app.py` expects methods / keys that the code doesn't provide. Quick fixes:
  - Edit `app.py` to access keys with `dict.get()` instead of direct indexing.
  - Implement `get_statistics()` in your agent (in `agent.py`) so it returns a dict with the expected monitoring fields such as `guardrail_monitor_summary`.

---

Development & extension notes
- To make the Filter tool more flexible, update `tools.py` to attempt partial and extension-insensitive matches (e.g., match `neural` to `neural.txt`).
- Add unit tests for loader, chunker, and tools under a `tests/` directory.
- Consider swapping FAISS for a managed vector DB for scale (Pinecone, Weaviate, Redis, Milvus) in production.
- Replace hard-coded keys and secrets with Vault or a secrets manager for production deployments.

Suggested improvements (short list)
- Add metrics (Prometheus) and structured logs (JSON) for real observability.
- Add streaming generation support for long answers.
- Add access control and rate-limits for the app.
- Support more file types (pptx, docx) and richer metadata (author, created_at).

Deliverables checklist (how to produce report/video)
- Project report (3-4 pages): architecture diagram (loader → chunker → embeddings → FAISS → agent → tools → UI), toolflow examples, guardrail design and limitations, and integration steps.
- Demo video (5–7 min): show Data Setup (load files), Chunking options (compare chunk counts), Agentic RAG (use three types of queries), Guardrail (show banned word trip), Logs & Safety Monitor.

---

If you want, I can:
- Update `requirements.txt` with compatible versions for your macOS/Python
- Patch `embeddings.py` to use the correct OpenAI client constructor for v2.x and remove `proxies`
- Make the Filter tool accept partial filename matches
- Implement `get_statistics()` or make `app.py` robust to missing stats

Tell me which of the above code changes you'd like me to make now and I'll apply them directly to the repository and run quick checks.

---

License & contact
- License: MIT (adjust as needed)
- Contact: Add your contact details here



