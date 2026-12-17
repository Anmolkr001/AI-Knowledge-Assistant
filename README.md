# AI Knowledge Assistant — RAG-Based Study and Knowledge System

A full-stack Retrieval-Augmented Generation (RAG) application built for students and faculty to upload study materials, ask natural-language questions with page-level citations, generate study guides, quizzes, flashcards, and placement interview practice questions, and track learning progress.

## Tech Stack

- **Frontend:** React.js (Vite, JavaScript), React Router DOM, Axios, Lucide React, pure CSS + CSS Modules
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy 2.0, Alembic
- **AI & RAG:** LangChain, LangGraph, ChromaDB, Sentence Transformers (embeddings & cross-encoder reranking), Hosted LLM API (configurable via environment variables, e.g., Google Gemini)
- **Database:** MySQL (relational data) + ChromaDB (vector embeddings)

## Project Structure

```text
AI-Knowledge-Assistant/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── graph/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── __init__.py
│   │   └── config.py
│   ├── tests/
│   ├── uploads/
│   ├── chroma_db/
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── styles/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

## Phase 1: Local Setup (Windows 11)

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env
```
