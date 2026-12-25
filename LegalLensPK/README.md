# LegalLens PK — AI-Powered Pakistani Legal Research & Document Management Platform

LegalLens PK is a Flask-based AI legal research, multilingual statutory search, and document analysis platform built specifically for **Pakistani law**. Users can search verified federal and provincial Acts, ask legal questions in **English**, **Urdu (اردو)**, or **Roman Urdu**, inspect original statutory provisions alongside verified citations, upload private legal PDFs for summarization and Q&A, organize findings into folders/notes/bookmarks, and evaluate retrieval quality across BM25, Dense FAISS, Hybrid RRF, and Cross-Encoder reranking.

> **Legal Information Disclaimer:** LegalLens PK is an AI-assisted legal research and educational tool. It is **not** a substitute for a qualified Pakistani advocate or a source of binding legal advice. The initial corpus covers a curated set of 8 verified Pakistani legislative instruments and does not represent all federal and provincial laws of Pakistan.

---

## Key Features

- **Public Pakistani Statutory Library:** Browse verified federal and provincial Acts with jurisdiction badges (Federal vs. Provincial), official source URLs, version identifiers, chapter/section hierarchy, plain-English explanations, and Urdu summaries.
- **Multilingual Query Processing:** Detects English, Urdu script, and Roman Urdu, applying configurable Roman Urdu & Urdu legal term normalization while preserving the original query.
- **Hybrid RAG Pipeline:**
  - **BM25** lexical search (`rank-bm25`)
  - **FAISS** dense vector search (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` with deterministic offline hash fallback)
  - **Reciprocal Rank Fusion (RRF)** merging BM25 and Dense rankings
  - **Cross-Encoder Reranking** (`cross-encoder/ms-marco-MiniLM-L-6-v2` with heuristic fallback)
  - **Google Gemini Developer API** (`google-genai`) grounded answer generation with retry, rate-limit, timeout, and quota handling
  - **Strict CitationValidator:** Rejects fabricated citations absent from retrieved evidence or the SQLAlchemy statutory database, returning an explicit insufficient-evidence response rather than guessing.
- **Private PDF Upload & Analyzer:** Secure per-user PDF upload (`%PDF-` signature validation), PyMuPDF text extraction with optional `pytesseract` OCR fallback, automated summarization, and page-grounded Q&A.
- **Personal Research Workspace:** Folders, saved research items, tags, research notes, bookmarks, chat history, and downloadable Markdown research reports with citations, URLs, retrieval dates, and legal disclaimers.
- **Role-Based Access Control (RBAC):** Public Visitor, Student/Researcher, Legal Reviewer, and Administrator roles enforced via `Flask-Login` and custom `@roles_required` decorators.
- **Admin & AI Evaluation Suite:** Full CRUD for Acts, Chapters, Sections, Categories, Keywords, Collections, Users/Roles, System Settings, Audit Logs, Index Rebuilding, and a 327-question multilingual benchmark comparing `bm25_only`, `dense_only`, `hybrid_rrf`, and `hybrid_rerank` using Recall@5, Recall@10, MRR, nDCG@5, Citation Accuracy, Groundedness, and Abstention Accuracy.

---

## Technology Stack

- **Backend:** Python 3.12, Flask 3.x (Application Factory & 8 Blueprints), Flask-SQLAlchemy, SQLAlchemy, Flask-Migrate (Alembic), Flask-WTF, WTForms, Flask-Login, Werkzeug password hashing, python-dotenv
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons, Jinja2 template inheritance & partials, vanilla JS (theme toggle, confirmation dialogs, loading states)
- **Database:** SQLite (default local development), PostgreSQL (`psycopg2-binary` + `docker-compose.yml` for production)
- **AI & Retrieval:** `google-genai`, `sentence-transformers`, `faiss-cpu`, `rank-bm25`, Reciprocal Rank Fusion, Cross-Encoder Reranking
- **Document Processing:** `PyMuPDF` (`fitz`), `Pillow`, `pytesseract` (optional OCR fallback)
- **Testing:** `pytest`, `pytest-mock`, Flask test client

---

## Architecture & Database Schema (40 SQLAlchemy Models)

The relational schema in `app/models/` implements **40 interconnected SQLAlchemy models** across 8 modules:

| Module | File | Models (5 per module = 40 total) |
| :--- | :--- | :--- |
| **A. Authentication & Users** | `app/models/authentication.py` | `User`, `Role`, `Permission`, `UserRole`, `LoginActivity` |
| **B. Legal Documents** | `app/models/legal_documents.py` | `LegalAct`, `DocumentVersion`, `LegalChapter`, `LegalSection`, `LegalSubsection` |
| **C. AI Knowledge & Retrieval** | `app/models/ai_retrieval.py` | `LegalChunk`, `EmbeddingRecord`, `SearchIndex`, `RetrievalLog`, `SourceReference` |
| **D. Chat & AI Research** | `app/models/chat.py` | `ChatSession`, `ChatMessage`, `AIResponse`, `AnswerCitation`, `AnswerFeedback` |
| **E. Research Workspace** | `app/models/research.py` | `ResearchFolder`, `SavedResearch`, `Bookmark`, `ResearchNote`, `ResearchTag` |
| **F. Document Uploads** | `app/models/uploads.py` | `UploadedDocument`, `ProcessingJob`, `ExtractedDocumentText`, `DocumentSummary`, `DocumentAccessLog` |
| **G. Legal Taxonomy** | `app/models/legal_taxonomy.py` | `LegalCategory`, `Jurisdiction`, `LegalKeyword`, `ActCategory`, `LegalCollection` |
| **H. Admin & Evaluation** | `app/models/administration.py` | `AuditLog`, `SystemSetting`, `IngestionLog`, `EvaluationQuestion`, `EvaluationResult` |

---

## Setup & Installation

### 1. Create and Activate a Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(On Linux/macOS: `source .venv/bin/activate`)*

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```powershell
Copy-Item .env.example .env
```

Key variables in `.env`:

- `SECRET_KEY`: Random Flask session secret key.
- `DATABASE_URL`: Defaults to local SQLite (`sqlite:///legallens_pk.db`); set to `postgresql+psycopg2://...` for PostgreSQL.
- `GEMINI_API_KEY`: Your Google AI Studio API key (`https://ai.google.dev/gemini-api/docs`). Never commit `.env` or hardcode keys.
- `GEMINI_MODEL`: Configurable Gemini model name (e.g., `gemini-3.5-flash-lite`).
- `ENABLE_LOCAL_TRANSFORMERS`: Set `True` to download/use HuggingFace SentenceTransformer & CrossEncoder models locally, or `False` for fast offline deterministic embeddings.

### 3. Apply Database Migrations

```powershell
python -m flask --app run.py db upgrade
```

*(If starting fresh without an existing `migrations/` directory, run `flask db init` and `flask db migrate` first.)*

### 4. Seed the Initial Legal Corpus & Benchmark Dataset

```powershell
python scripts/seed_database.py
```

This seeds:
- **4 System Roles** & **7 Permissions**
- **3 Demo Accounts:**
  - Administrator: `admin@legallens.pk` / `Admin@12345`
  - Reviewer: `reviewer@legallens.pk` / `Reviewer@12345`
  - Student/Researcher: `researcher@legallens.pk` / `Research@12345`
- **8 Verified Pakistani Statutes** (Constitution of Pakistan 1973, PECA 2016, PPC 1860, CrPC 1898, CPC 1908, Muslim Family Laws Ordinance 1961, Punjab Consumer Protection Act 2005, Payment of Wages Act 1936)
- **327 Multilingual Evaluation Questions** (English, Urdu, Roman Urdu + Unanswerable queries)
- **BM25 + FAISS Search Indexes**

---

## Running the Application

### Local Development

```powershell
python run.py
```

Open `http://127.0.0.1:5000` (or your configured `FLASK_RUN_PORT`) in your browser.

### Docker & PostgreSQL Deployment

```powershell
docker compose up --build
```

The container entrypoint ([docker/entrypoint.sh](docker/entrypoint.sh)) automatically runs `flask db upgrade`, seeds the initial corpus on an empty database, and serves the app via `gunicorn` on `0.0.0.0:${PORT:-5000}` (compatible with Docker Compose, Railway, Render, Fly.io, and Hugging Face Spaces).

---

## Operational & Maintenance Commands

### Ingest a Legislative PDF into an Act

```powershell
python scripts/ingest_legal_data.py --act-id 2 --pdf-path path/to/peca_2016.pdf
```

### Rebuild BM25 and FAISS Indexes

```powershell
python scripts/rebuild_indexes.py
```

### Run Retrieval Evaluation Experiments

```powershell
python scripts/run_evaluation.py
```

### Run Automated Tests (`pytest`)

```powershell
python -m pytest -v
```

All tests mock external Gemini API calls and require neither a live `GEMINI_API_KEY` nor external network access.

---

## Known Limitations

- **Corpus Scope:** The initial FYP database contains 8 foundational Pakistani Acts (46 sections) rather than the entire body of Pakistani case law and statutory codes.
- **OCR Fallback:** Scanned image-only PDFs require the external `Tesseract OCR` binary installed on the host OS for `pytesseract` extraction; otherwise PyMuPDF extracts embedded text layers cleanly.
- **Gemini Quota & Connectivity:** AI synthesis depends on a valid `GEMINI_API_KEY` and available Google AI Studio free-tier quota. When unavailable or rate-limited, LegalLens PK gracefully falls back to verified local statutory retrieval without fabricating AI answers.
- **Offline Transformer Fallback:** When HuggingFace models cannot be downloaded or `ENABLE_LOCAL_TRANSFORMERS=False`, `EmbeddingService` uses deterministic 384-dimensional feature-hashed word + character-trigram embeddings for FAISS.
