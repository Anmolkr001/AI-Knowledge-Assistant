# AI Knowledge Assistant — RAG-Based Study and Knowledge System

A production-style, full-stack **Retrieval-Augmented Generation (RAG)** platform built for students and faculty to upload study documents, ask natural-language and follow-up questions with **verified page-level citations**, generate study guides, quizzes, flashcards, and placement interview practice questions, track learning progress, and review questionable AI responses.

---

## System Architecture

```mermaid
flowchart LR
    UI["React Frontend (Vite + Pure CSS Modules)"] -->|REST + JWT| API["FastAPI Backend"]
    API --> AUTH["Auth & RBAC Service"]
    API --> DOCS["Document Ingestion Pipeline"]
    DOCS --> CHUNK["Token-Aware Chunking (500t / 100t)"]
    CHUNK --> EMB["Sentence Transformers Embeddings"]
    EMB --> CHROMA[("ChromaDB Persistent Vector Store")]
    API --> GRAPH["LangGraph 8-Node Workflow"]
    GRAPH --> RET["Two-Stage Retrieval + Cross-Encoder Reranking"]
    RET --> CHROMA
    GRAPH --> LLM["Hosted LLM API (Google Gemini)"]
    GRAPH --> CIT["Citation Validation & Anti-Hallucination"]
    API --> STUDY["Study Guides, Quizzes, Flashcards & Interview Prep"]
    API --> ADMIN["Progress, Admin Dashboard & Human Review Queue"]
    API --> MYSQL[("MySQL 8.0 (SQLAlchemy 2.0 + Alembic)")]
```

---

## Technology Stack

- **Frontend:** React.js, Vite, JavaScript, React Router DOM, Axios, Lucide React, `react-markdown` + `remark-gfm`, pure CSS + CSS Modules with Light/Dark theme variables (zero CSS frameworks)
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, bcrypt, PyJWT
- **AI & RAG:** LangChain, LangGraph, ChromaDB (cosine similarity), Sentence Transformers (`all-MiniLM-L6-v2` embeddings + `ms-marco-MiniLM-L-6-v2` cross-encoder reranking), Hosted LLM API (configurable via `.env`, default Google Gemini — no Ollama/local LLMs)
- **Databases:** MySQL 8.0 (13 normalized relational tables) + ChromaDB (persistent vector store)
- **Testing & Deployment:** `pytest`, `httpx`, `vitest`, `@testing-library/react`, Docker & Docker Compose

---

## Project Structure

```text
AI-Knowledge-Assistant/
├── backend/
│   ├── alembic/                  # Alembic migrations
│   ├── app/
│   │   ├── api/                  # auth, documents, chat, conversations, study, quizzes, flashcards, progress, admin, reviews, health
│   │   ├── graph/                # LangGraph state, 8 controlled nodes, and StateGraph workflow
│   │   ├── models/               # SQLAlchemy 2.0 models (13 normalized MySQL tables)
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   ├── services/             # ingestion, chunking, embeddings, vector store, retrieval, reranker, LLM, citations, study, quiz, flashcard, progress, admin, security
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── evaluation/               # Fixed benchmark dataset & evaluation runner
│   ├── tests/                    # Automated pytest suites
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── styles/
│   │   └── tests/
│   ├── .env.example
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docs/
│   ├── FINAL_YEAR_PROJECT_REPORT_OUTLINE.md
│   └── TECHNICAL_INTERVIEW_GUIDE.md
├── docker-compose.yml
├── .gitignore
└── README.md
```

---

## Local Installation & Running (Windows 11 + VS Code)

### Prerequisites
- Python 3.12+
- Node.js 20+ / npm
- MySQL Server 8.0+
- Hosted LLM API key (e.g., Google Gemini API key)

### 1. Create MySQL Database
```sql
CREATE DATABASE IF NOT EXISTS ai_knowledge_assistant
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 2. Backend Setup
```powershell
cd d:\AI-Knowledge-Assistant\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set at minimum:
- `MYSQL_PASSWORD=<your_mysql_password>`
- `JWT_SECRET_KEY=<long_random_secret>`
- `LLM_API_KEY=<your_gemini_api_key>`

Run Alembic migrations and start FastAPI:
```powershell
alembic revision --autogenerate -m "initial_schema"
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup
```powershell
cd d:\AI-Knowledge-Assistant\frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Access locally:
- **Frontend UI:** `http://localhost:5173`
- **Backend Swagger Docs:** `http://127.0.0.1:8000/docs`

---

## Docker Compose Deployment

1. Ensure `backend/.env` exists (copied from `backend/.env.example`) with your `LLM_API_KEY` and MySQL settings (`MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`).
2. Start the full stack (`mysql`, `backend`, `frontend` Nginx):
   ```powershell
   docker compose up --build -d
   ```
3. Open `http://localhost:3000` (Nginx serves the React SPA and proxies `/api/*` to FastAPI).

---

## API Overview

| Prefix | Capabilities |
| :--- | :--- |
| `/api/health` | Service, MySQL (`/db`), and ChromaDB (`/vector-store`) health checks |
| `/api/auth` | Registration (with staff invite code), bcrypt login, JWT `/me`, RBAC verification |
| `/api/documents` | Secure upload (PDF, DOCX, TXT, MD, CSV), extracted preview, chunks, vector search, re-upload, delete |
| `/api/chat` | LangGraph-orchestrated RAG Q&A with follow-up rewriting, reranking, and validated citations |
| `/api/conversations` | User-isolated chat history CRUD |
| `/api/study` | Structured Study Guide Generator (`/guide`) and Placement Interview Practice (`/interview`) |
| `/api/quizzes` | Quiz generation and deterministic backend grading (MCQ, True/False, Short Answer) |
| `/api/flashcards` | Flashcard generation and MySQL recall mastery tracking (`know` / `review_again`) |
| `/api/progress` | Student Dashboard metrics and topic progress tracking |
| `/api/admin` | Staff-only system overview, user management, document management, evaluation report |
| `/api/reviews` | Student response flagging and faculty review queue decisions |

---

## Running Tests & RAG Evaluation

```powershell
# Backend pytest suite
cd d:\AI-Knowledge-Assistant\backend
.\.venv\Scripts\Activate.ps1
pytest -v

# RAG Evaluation (retrieval-only or full end-to-end with hosted LLM)
python -m evaluation.run_evaluation --mode retrieval
python -m evaluation.run_evaluation --mode full

# Frontend component tests
cd d:\AI-Knowledge-Assistant\frontend
npm test
```
