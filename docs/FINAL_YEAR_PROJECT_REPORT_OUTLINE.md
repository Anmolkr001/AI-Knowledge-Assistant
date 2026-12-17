# B.Tech Final-Year Project Report Outline
## AI Knowledge Assistant: RAG-Based Study and Knowledge System

### Chapter 1: Introduction
1.1 Background and Motivation (information overload in academic PDFs/notes, LLM hallucinations in generic chatbots)  
1.2 Problem Statement (need for citation-grounded, syllabus-aligned Q&A and automated study tools)  
1.3 Project Objectives (page-level citations, multi-format ingestion, adaptive study tools, faculty governance)  
1.4 Scope and Limitations (text-based PDFs vs OCR, hosted LLM API dependency)

### Chapter 2: Literature Survey
2.1 Traditional Keyword Search vs Semantic Vector Search  
2.2 Retrieval-Augmented Generation (RAG) Architectures  
2.3 Bi-Encoder vs Cross-Encoder Reranking  
2.4 Stateful AI Orchestration with LangGraph  

### Chapter 3: System Analysis and Requirements
3.1 Functional Requirements (Student, Faculty/Staff, Ingestion, RAG Chat, Study Tools, Progress, Review Queue)  
3.2 Non-Functional Requirements (Security, RBAC, Rate Limiting, Latency, Scalability)  
3.3 Hardware and Software Specifications  

### Chapter 4: System Architecture and Database Design
4.1 Modular Three-Tier Architecture (React SPA → FastAPI REST API → MySQL + ChromaDB + Hosted LLM)  
4.2 Relational Database Design (13 Normalized MySQL Tables: `users`, `documents`, `conversations`, `messages`, `quiz_sessions`, `quiz_questions`, `quiz_answers`, `flashcards`, `flashcard_progress`, `study_progress`, `review_queue`, `review_decisions`, `workflow_checkpoints`)  
4.3 Vector Database Design (ChromaDB Cosine HNSW Index and Metadata Filtering)  

### Chapter 5: Methodology and Implementation
5.1 Secure Multi-Format Document Ingestion Pipeline (`pypdf`, `python-docx`, CSV/MD/TXT, magic-byte validation)  
5.2 Token-Aware Chunking (500 tokens, 100 overlap via `tiktoken`) and Sentence Transformers Embeddings  
5.3 Two-Stage Retrieval and Cross-Encoder Reranking (`ms-marco-MiniLM-L-6-v2` + sigmoid normalization)  
5.4 Citation Generation and Anti-Hallucination Validation  
5.5 Controlled 8-Node LangGraph Workflow (Classification, Query Rewriting, Retrieval, Generation, Validation, Retry, Human Review Escalation, Finalize)  
5.6 Study Tools (Study Guides, Programmatic Quiz Grader, Spaced-Recall Flashcards, Placement Interview Prep)  

### Chapter 6: Security Architecture
6.1 Authentication and RBAC (`bcrypt` + `PyJWT` + invite-code staff protection)  
6.2 Upload Security (Extension/MIME/Signature checks, streaming size limits, path traversal protection)  
6.3 AI Defenses (XML `<context>` isolation, prompt-injection classifier, sliding-window rate limiter, SSRF URL guard)  

### Chapter 7: Testing and Evaluation
7.1 Automated Unit & Integration Testing (`pytest` + `vitest`)  
7.2 Fixed Evaluation Benchmark (`eval_dataset.json` across answerable, unanswerable, follow-up, out-of-scope, injection cases)  
7.3 Measured Results Summary (paste actual measured table from `backend/evaluation/EVALUATION_REPORT.md` after execution)  

### Chapter 8: Conclusion and Future Scope
8.1 Conclusion  
8.2 Future Enhancements (OCR for scanned PDFs, streaming SSE responses, LMS integration)
