# Technical Interview Preparation Guide

Use these concise, accurate architectural explanations during your B.Tech viva and software engineering interviews:

---

### 1. Why did you use both MySQL and ChromaDB instead of a single database?
- **MySQL** handles relational, transactional data (`users`, `conversations`, `messages`, `quiz_sessions`, `flashcard_progress`, `review_queue`) with ACID guarantees and foreign-key integrity.
- **ChromaDB** is specialized for HNSW approximate nearest-neighbor vector search over dense 384-dimensional embeddings with cosine similarity. Keeping them separate ensures clean separation of concerns and avoids bloating MySQL with high-dimensional float arrays.

### 2. Why did you use token-aware chunking inside each page segment?
- Arbitrary character splitting can cut sentences mid-word and lose track of page numbers. By running `RecursiveCharacterTextSplitter.from_tiktoken_encoder(chunk_size=500, chunk_overlap=100)` **per extracted page segment**, every chunk respects LLM token budgets, keeps semantic overlap across boundaries, and preserves exact `page_number` metadata for citations.

### 3. Explain Two-Stage Retrieval (Bi-Encoder vs. Cross-Encoder).
- **Stage 1 (Bi-Encoder `all-MiniLM-L6-v2`):** Encodes query and chunks independently—fast enough to search thousands of vectors in ChromaDB to fetch the top 10 candidates.
- **Stage 2 (Cross-Encoder `ms-marco-MiniLM-L-6-v2`):** Encodes `(query, chunk)` jointly with full cross-attention, capturing negations and exact relationships to rerank the top 4 chunks and filter out false positives via sigmoid thresholding.

### 4. How do you prevent the LLM from hallucinating fake citations?
- We bind retrieved chunks to `[Source 1]..[Source N]` inside `<context>`, and `citation_service.py` parses the LLM response deterministically: any out-of-range `[Source 99]` or unretrieved `[Book, Page 999]` is flagged and stripped, and all displayed citation cards (`document_id`, `document_name`, `page_number`, `source_text`) are constructed strictly from verified ChromaDB metadata.

### 5. Why use LangGraph instead of a single chain or an autonomous agent?
- Autonomous agents can loop unpredictably and waste LLM calls. Our **8-node `StateGraph`** enforces deterministic program control: prompt injections exit immediately without touching retrieval/LLM; retrieval retries at most once with `deeper_search=True`; invalid citations retry generation at most once; and persistently unverifiable answers escalate automatically to MySQL `review_queue` for faculty review.

### 6. How are quizzes graded without LLM bias?
- Never trust an LLM to compute final student grades. `quiz_service.py` grades `MCQ` and `True/False` by normalized exact/option-letter matching, and grades `Short Answer` deterministically using stopword-filtered content-token recall combined with `SequenceMatcher` similarity (`1.0`, `0.5`, `0.0`).

### 7. What security controls protect the system?
- `bcrypt` password hashing + `HS256` JWT Bearer tokens + `require_staff` RBAC + `STAFF_INVITE_CODE` preventing privilege escalation.
- Extension, MIME, and magic-byte file verification + chunked upload size caps + UUID filenames with `is_relative_to()` path-traversal defense.
- Sliding-window per-user rate limiting (`429`), SSRF private/metadata IP blocking, XML `<context>` untrusted-data isolation, and prompt-injection detection.
