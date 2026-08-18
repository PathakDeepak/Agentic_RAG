# Agentic RAG Platform

A production-style, multi-tenant Retrieval-Augmented Generation (RAG) platform with role-based access control, per-user document isolation, agentic tool orchestration, safety guardrails, and a dark-themed Streamlit UI.

---

## Features

- **Multi-tenant auth** — login, registration, admin/user roles, bcrypt password hashing
- **Per-user document isolation** — each user's uploads and vector index are fully separate
- **Browser file upload** — upload `.txt`, `.md`, `.pdf` directly from the UI, no folder access needed
- **Persistent vector index** — ChromaDB stores embeddings on disk; index auto-restores on login, no re-upload required
- **Agentic tool routing** — three tools auto-selected based on query wording (Retriever, Filter, Elaborator)
- **Multiple conversation threads per user** — create, switch between, and delete independent chat threads; each is fully isolated for follow-up context
- **Follow-up conversation support** — the LLM receives the single most recent Q&A turn from the active thread for follow-up questions, bounding token cost regardless of thread length; skipped automatically for standalone questions
- **Per-query model selection** — pick which LLM answers each query from an admin-managed catalog
- **Admin-managed LLM model catalog** — add, remove, or change the default model at runtime from the Settings UI; no code change or redeploy needed
- **Strict document-only answers** — the LLM is instructed never to use general internet knowledge; if the answer isn't in your documents, it says so
- **Safety guardrails** — blocks credential/password requests, suspicious patterns, and banned content on both input and output
- **Admin dashboard** — usage metrics, charts, user management, audit log, system settings
- **Docker deployment** — single `docker compose up --build`, with data split across dedicated named volumes per data type

---

## Project layout

```
Agentic_RAG/
├── agentic_rag_project/
│   ├── app.py              # Streamlit entry point, auth gate, sidebar nav
│   ├── agent.py            # Agentic pipeline, tool routing, conversation history
│   ├── tools.py            # Retriever / Filter / Elaborator tools
│   ├── embeddings.py       # sentence-transformers + ChromaDB index management
│   ├── chunking.py         # Fixed / Sentence / Paragraph chunking strategies
│   ├── guardrails.py       # Input & output safety checks
│   ├── database.py         # SQLAlchemy models (User, Document, Conversation, AuditLog)
│   ├── auth.py             # bcrypt hashing, authenticate, register, audit helpers
│   ├── loader.py           # File parsing utilities
│   ├── data/               # Sample documents
│   ├── views/
│   │   ├── login_view.py
│   │   ├── user_documents.py
│   │   ├── user_query.py
│   │   ├── user_history.py
│   │   ├── user_profile.py
│   │   ├── admin_dashboard.py
│   │   ├── admin_users.py
│   │   ├── admin_conversations.py
│   │   ├── admin_documents.py
│   │   ├── admin_settings.py
│   │   └── admin_audit.py
│   └── logs/               # Runtime logs (gitignored)
├── chromadb/               # ChromaDB persistent storage (gitignored)
├── uploads/                # User uploaded files (gitignored)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── MANUAL.md               # Full user & admin manual
└── README.md
```

---

## Quick start

### 1. Clone and create a virtual environment

```bash
git clone <repo-url>
cd Agentic_RAG
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

The first run downloads the `all-MiniLM-L6-v2` embedding model (~90 MB) from HuggingFace automatically.

### 2. Get a free Groq API key

Sign up at [console.groq.com/keys](https://console.groq.com/keys), create a key, and copy it.

### 3. Configure environment variables

Copy the example and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```env
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

LLM_MODEL_NAME=llama-3.1-8b-instant

ADMIN_EMAIL=admin@company.com
ADMIN_USERNAME=admin
ADMIN_PASSWORD=Admin@1234
```

> **Change the admin credentials** before deploying — these are seeded into the database on first run.

### 4. Run the app

```bash
cd agentic_rag_project
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) and log in with your admin credentials.

---

## Available Groq models

| Model | Speed | Best for |
|---|---|---|
| `llama-3.1-8b-instant` | Fastest | **Default — most queries** |
| `llama-3.3-70b-versatile` | Moderate | Complex analysis, long answers |
| `gemma2-9b-it` | Fast | Alternative option |

Switch models any time from the admin **Settings** tab — no restart needed.

> `llama3-8b-8192` was decommissioned by Groq. Use `llama-3.1-8b-instant` instead.

---

## Docker deployment

```bash
docker-compose up --build
```

Volumes in `docker-compose.yml` mount `uploads/`, `chromadb/`, and the SQLite database outside the container so data survives restarts.

---

## How the RAG pipeline works

```
User question
      │
      ▼
 Input safety check  ──── blocked? ─► warning message
      │
      ▼
 Tool selector  (reads query wording)
      ├─ RETRIEVER    default
      ├─ FILTER       query mentions a filename
      └─ ELABORATOR   query asks for detail/elaboration
      │
      ▼
 Conversation history injected?
      ├─ Yes  (follow-up detected: "that", "more about", "elaborate", etc.)
      └─ No   (standalone question — zero extra tokens)
      │
      ▼
 ChromaDB semantic search  ──► top-K relevant passages
      │
      ▼
 Groq LLM  (context = passages only, internet knowledge forbidden)
      │
      ▼
 Output safety check  ──── blocked? ─► warning message
      │
      ▼
 Answer shown + saved to DB + audit logged
```

---

## The 3 tools and when they trigger

| Tool | Trigger | Behaviour |
|---|---|---|
| **RETRIEVER** | Any normal question | Semantic search across all user documents, answer from top-K chunks |
| **FILTER** | `"from filename.pdf ..."` or `"in file ..."` | Restricts search to that specific file only |
| **ELABORATOR** | *carefully / thoroughly / in-depth / please explain / tell me more* | Rewrites the query to be more specific before searching, returns a longer answer |

---

## Safety guardrails

Two checks run on every query — one before the LLM is called, one after:

**Blocked at input:**
- Password / credential requests (`password`, `api key`, `access token`, `give me credentials`, etc.)
- Suspicious patterns (`hack`, `exploit`, `sql inject`, `malware`, etc.)
- Queries over 5,000 characters

**Blocked at output:**
- Responses containing classified / restricted / top-secret content markers

**Strict document boundary:**
The LLM is explicitly instructed: *"Do NOT use your general training knowledge. If the answer is not in the provided context, say so."* Questions about things not in your documents return `"I could not find information about this in your uploaded documents."` — not a generic internet answer.

---

## What gets committed to git

Only code. All runtime data is gitignored:

| Committed | Gitignored |
|---|---|
| All `.py` source files | `*.db` (SQLite database — user data) |
| `requirements.txt` | `chromadb/` (vector embeddings) |
| `Dockerfile`, `docker-compose.yml` | `uploads/` (user uploaded files) |
| `.env.example` (placeholder values) | `.env` (real API keys) |
| `README.md`, `MANUAL.md` | `logs/` (runtime logs) |

Anyone who clones the repo gets the code only. They set their own `.env` and start with a fresh empty database.

---

## Troubleshooting

**"No index loaded" on Query page after login**
The agent auto-restores from ChromaDB on every login. If you see this, it means no index has been built yet for your account — go to Documents, upload files, and click **Build Vector Index** once.

**Groq API errors**
- Verify `GROQ_API_KEY` is set in `.env`
- Check [console.groq.com](https://console.groq.com) that the key is active
- If you hit rate limits (free tier: 6,000 tokens/min), wait a moment and retry

**Scanned PDF returns empty text**
The PDF parser reads text layers only. Image-based / scanned PDFs need OCR preprocessing before upload.

**ChromaDB collection already exists error after rebuild**
The system clears the existing collection before rebuilding. If you see this, restart the Streamlit server and try again.

---

## License

MIT — adjust as needed.
