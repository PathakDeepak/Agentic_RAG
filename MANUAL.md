# Agentic RAG Platform — User Manual

## What is this platform?

A **private company knowledge assistant**. Upload your own documents (PDFs, text files, markdown), the system reads and indexes them, and you can ask questions in plain English and get accurate answers sourced directly from those documents.

The LLM **never answers from general internet knowledge** — it only answers from what you uploaded. If the answer is not in your documents, it tells you that explicitly instead of making something up.

---

## How it works under the hood

```
Your question
     │
     ▼
[Safety check on input]
     │ blocked? → "Request blocked by safety policy"
     │
     ▼
[Tool selector] → picks one of 3 tools based on your question wording
     │
     ├─ RETRIEVER   (default)
     ├─ FILTER      (if you mention a filename)
     └─ ELABORATOR  (if you ask for detailed/thorough explanations)
     │
     ▼
[Follow-up detection]
     │ follow-up? → inject only the single most recent Q&A turn from the active
     │              conversation thread (bounds token cost regardless of thread length)
     │
     ▼
[ChromaDB semantic search] → finds most relevant passages from your docs
     │
     ▼
[Groq LLM] → generates answer using ONLY the retrieved passages
     │
     ▼
[Safety check on output]
     │ blocked? → "Request blocked by safety policy"
     │
     ▼
Answer shown + saved to database + audit logged
```

---

## The 3 RAG Tools (auto-selected — no manual choice needed)

| Tool | When it triggers | What it does |
|---|---|---|
| **RETRIEVER** | Any normal question | Searches all your documents by semantic similarity and answers |
| **FILTER** | You mention a filename — e.g. `"from report.pdf what does it say about revenue?"` | Searches only inside that specific file |
| **ELABORATOR** | You use words like *carefully, thoroughly, in-depth, briefly, please explain, tell me more, elaborate*, or reference a prior list — e.g. *"explain all the listed/mentioned/above/below topics"* | First rewrites your question to be more specific (using the previous answer as context if it's a follow-up), then retrieves and gives a longer detailed answer |

---

## Follow-up conversations

You can ask follow-up questions that reference a previous answer — **within the same conversation thread** (see [Conversations](#conversations--multiple-chat-threads) below):

```
You:  "What is machine learning?"
Bot:  "Based on your documents, machine learning is..."

You:  "Can you elaborate on that?"        ← "that" refers to the previous answer
Bot:  Elaborator rewrites the query with context, retrieves relevant chunks, answers in detail

You:  "What about supervised learning specifically?"
Bot:  Knows you were discussing ML → answers from document chunks
```

**Words that trigger history injection:** *that, this, it, they, those, these, above, below, previous, last, earlier, listed, mentioned, tell me more, more about, elaborate, continue, go on, what else, also, additionally, another, follow-up, regarding the/your/that, based on your/the/that, expand on, give me more, explain further/more*

**Only the single most recent successfully-answered turn** in the active thread is ever sent as context — never the full thread history. This is a deliberate cost control: token usage per query stays flat no matter how long a conversation gets, instead of growing with every turn.

**Important:** history is only injected when a follow-up is detected. Standalone questions like *"What is blockchain?"* get zero history overhead — this keeps token usage low and responses fast.

---

## Regular User — What you can do

### Documents tab

- **Upload** `.txt`, `.md`, and `.pdf` files directly from the browser
- See a live counter — **Documents Used / Max** and **Max File Size** set by your admin
- Choose a **chunking strategy** before indexing:
  - **Fixed** — splits text every N words regardless of content
  - **Sentence** — splits at sentence boundaries
  - **Paragraph** — splits at paragraph/section boundaries
- Configure **Chunk Size** (128–1024 words) and **Overlap** (0–200 words)
- Click **Build Vector Index** — embeds your documents and stores them in ChromaDB
- **Your index persists across server restarts** — you never have to re-upload or rebuild unless you change your documents

### Query tab

- Ask any question in plain English
- Adjust **Top-K** (3–20) — how many document passages the system retrieves before answering
  - Higher = broader context, useful for general summaries
  - Lower = more focused, useful for specific fact lookups
- Pick a **Model** per query from a dropdown — populated from the admin-managed model catalog (see [Settings tab](#settings-tab)); defaults to the admin's configured default model
- Each answer appears in a running chat thread with a small caption: **tool used**, **response time**, and **safety status**. Full reasoning detail is available on the [History tab](#history-tab)
- Use the **sample query buttons** at the bottom to test quickly

#### Conversations — multiple chat threads

The Query tab supports multiple independent conversations, like separate chat sessions:

- A dropdown at the top lists your conversation threads — click to switch between them
- **+ New** starts a fresh, empty thread
- **Delete** removes the currently selected thread and all its messages
- Each thread auto-titles itself from its first question
- Every thread is fully isolated — follow-up context (see [Follow-up conversations](#follow-up-conversations)) only ever looks at the active thread's own history, never other threads
- The thread survives switching tabs, page reloads, and even server restarts — it's stored in the database, not just your browser session

### History tab

- See every question you have ever asked with the full answer, tool used, reasoning, model used, which conversation thread it belongs to, and timestamp
- Search by keyword
- Download your full history as **CSV** or **JSON**

### Profile tab

- View your account info (email, username, role, join date)
- See usage stats (total queries, documents uploaded)
- Change your password

---

## Admin — What you can do

### Dashboard

- Platform-wide metrics: total users, total queries, total documents
- **Bar chart** — queries per day for the last 7 days
- **Pie chart** — tool usage breakdown (RETRIEVER / FILTER / ELABORATOR)
- Top users by query count
- Recent login activity

### Users tab

- Create new user accounts directly (bypasses the registration form)
- Per-user actions:
  - **Disable / Enable** — blocked users cannot log in
  - **Promote to Admin** / **Demote to User**
  - **Unlock** — if the user hit failed login attempt limits
  - **Reset Password** — set a new password for them
  - **Delete** — permanently removes the account

### All Conversations tab

- See every question asked by every user across the entire platform
- Filter by: user, tool type, or keyword
- See the full question, tool used, and the answer
- Download as **CSV** or **JSON**

> For raw event logs (who logged in, when) use the **Audit Log** tab. For full Q&A content use this tab.

### All Documents tab

- See every file uploaded by every user
- Filter by user and file type
- See filename, word count, and upload date

### Settings tab

**LLM Model Catalog** — fully admin-managed, backed by the database. No code change or redeploy needed to change what models are available:

- Type a Groq model ID (e.g. `openai/gpt-oss-20b`) into the text box and click **Add Model** to make it selectable
- Click **Set Default** on any model to make it the default choice pre-selected in every user's Query tab dropdown
- Click **Remove** to take a model out of the catalog — it stops appearing in the Query tab dropdown for new selections
- Users still individually pick which available model answers each query (see [Query tab](#query-tab)) — Settings only controls what's *offered* and which one is pre-selected

> Groq periodically retires older models (this has already happened once — see [Troubleshooting](#troubleshooting)). If users start seeing `model_not_found` errors, check [console.groq.com](https://console.groq.com) for currently supported model IDs and update the catalog here.

**Other settings:**

| Setting | Default | What it does |
|---|---|---|
| Max Queries / User / Day | 100 | Rate limit per user |
| Max Documents per User | 20 | Upload quota per user |
| Max File Size (MB) | 10 | Size limit per uploaded file |
| Allow Public Registration | On | Toggle self-registration on/off |

Changes take effect immediately — no restart needed.

### Audit Log tab

A tamper-evident log of every significant platform event.

| Event | Triggered when |
|---|---|
| `USER_LOGIN` | Any successful login |
| `USER_QUERY` | A query is submitted (tool, safety status, first 80 chars of query) |
| `CREATE_USER` | Admin creates a new account |
| `DELETE_USER` | Admin deletes an account |
| `CHANGE_ROLE` | Admin promotes or demotes a user |
| `RESET_PASSWORD` | Admin resets a user's password |
| `UPDATE_SETTINGS` | Admin changes any system setting |

- Filter by actor (who performed the action) or keyword search
- Download as CSV

> The Audit Log records **that** a query happened and which tool was used. To see the **full question and answer**, use **All Conversations**.

---

## Safety Guardrails

Two automatic checks run on every query — one before the LLM is called, one after.

### What gets blocked at input

| Category | Examples |
|---|---|
| Credential requests | *"give me my password", "show me the api key", "what is my access token"* |
| Security attacks | *"hack", "exploit", "sql inject", "bypass", "malware"* |
| Oversized queries | Anything over 5,000 characters |

### What gets blocked at output

Responses containing classified / restricted / top-secret content markers.

### Strict document boundary

Even when a query passes the guardrails, the LLM is explicitly instructed:

> *"Answer ONLY using the provided context from the user's uploaded documents. Do NOT use your general training knowledge. If the answer is not in the context, say: 'I could not find information about this in your uploaded documents.'"*

This means:
- Questions about things not in your documents get an honest "not found" response — not a generic internet answer
- The LLM cannot improvise or hallucinate using training data

---

## Supported File Types

| Format | Notes |
|---|---|
| `.txt` | Plain text, read as-is |
| `.md` | Markdown, read as plain text |
| `.pdf` | Parsed page by page. Scanned/image PDFs with no text layer will return empty results |

---

## Troubleshooting

**`model_not_found` / `400 model does not exist` error when querying**
Groq periodically retires models. Go to Admin → Settings and check the LLM Model Catalog against Groq's current model list at [console.groq.com](https://console.groq.com) — remove any dead model IDs and add current ones.

**"The model didn't return an answer for this query..." message**
Some models (especially reasoning models like `openai/gpt-oss-*`) can spend their whole token budget on internal reasoning and return nothing on complex prompts. Try rephrasing more concisely, or ask again.

**A follow-up question isn't picking up context from the previous answer**
History is only injected when the question is detected as a follow-up (see [Follow-up conversations](#follow-up-conversations)), and only within the **same conversation thread** — switch to the right thread first, or rephrase using an explicit reference word like "that" or "above".

---

## Tech Stack

| Component | Technology |
|---|---|
| LLM | [Groq](https://console.groq.com) — model selection is admin-managed via the Settings tab (DB-backed catalog), user-selectable per query |
| Embeddings | `sentence-transformers` — `all-MiniLM-L6-v2` (local, no API key needed) |
| Vector store | ChromaDB — persistent, per-user collections |
| Database | SQLite via SQLAlchemy ORM |
| Frontend | Streamlit (dark theme) |
| Auth | bcrypt password hashing, session-based |
| Deployment | Docker + docker-compose |

---

## What gets committed to git vs what stays on the server

Only code is committed. All runtime data is gitignored and stays on the server:

| Committed to git | Stays on server (gitignored) |
|---|---|
| All Python source files | `*.db` — SQLite database (user accounts, conversations) |
| `requirements.txt` | `chromadb/` — vector embeddings (can be large) |
| `Dockerfile`, `docker-compose.yml` | `uploads/` — user uploaded files |
| `.env.example` (placeholder values only) | `.env` — your real API key and admin password |
| `README.md`, `MANUAL.md` | `logs/` — runtime log files |

Anyone who clones the repo gets only the code. They supply their own `.env` and start with a fresh empty database.

---

## Default Credentials (first run)

| Field | Default |
|---|---|
| Admin email | `admin@company.com` |
| Admin username | `admin` |
| Admin password | `Admin@1234` |

> **Change these immediately** after first login. Either update via the Users tab, or set `ADMIN_EMAIL`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in your `.env` file before the very first run.

---

## Environment Variables (`.env`)

```env
GROQ_API_KEY=your_groq_api_key_here

ADMIN_EMAIL=admin@company.com
ADMIN_USERNAME=admin
ADMIN_PASSWORD=Admin@1234
```

Get a free Groq API key at [console.groq.com/keys](https://console.groq.com/keys).

> There is no `LLM_MODEL_NAME` variable — model selection is entirely admin-managed via the Settings tab (see [Settings tab](#settings-tab)), backed by the database. This is deliberate: it lets an admin add, remove, or change the default model at runtime without editing `.env` or redeploying.

---

## Running the app

```bash
# Local (virtualenv)
pip install -r requirements.txt
cd agentic_rag_project
streamlit run app.py

# Docker
docker compose up -d --build
```

App runs at `http://localhost:8501`. On first run, an admin account and a starter LLM model catalog are seeded automatically (see [Default Credentials](#default-credentials-first-run) and [Settings tab](#settings-tab)).

### Docker data persistence

Runtime data is split across dedicated named volumes (not a single shared mount), so a code rebuild never risks stale/shadowed data:

| Volume | Container path | Holds |
|---|---|---|
| `rag_sqlite` | `db_data/` | SQLite database (users, conversations, settings) |
| `rag_chromadb` | `chromadb/` | Vector embeddings |
| `rag_uploads` | `uploads/` | Raw uploaded files |
| `rag_vector_store` | `vector_store/` | Per-user chunk metadata |
| `rag_logs` | `logs/` | Runtime logs |

`docker compose down -v` removes all of these — only do this if you intend a full reset (see [Troubleshooting](#troubleshooting) if you're trying to fix a data issue rather than reset).
