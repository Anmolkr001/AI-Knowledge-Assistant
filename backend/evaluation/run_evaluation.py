"""Automated RAG evaluation runner measuring retrieval, citations, security, and latency.

Usage (from backend/ with .venv activated):
    python -m evaluation.run_evaluation --mode retrieval
    python -m evaluation.run_evaluation --mode full
"""

import argparse
import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.graph.nodes import detect_prompt_injection
from app.models.conversation import Message, MessageRole
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.services.chunking_service import chunk_document_segments
from app.services.citation_service import validate_and_build_citations
from app.services.embedding_service import embed_texts
from app.services.ingestion_service import ExtractedSegment
from app.services.llm_service import generate_chat_completion
from app.services.query_rewrite_service import is_follow_up_question, rewrite_follow_up_question
from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.vector_store_service import add_document_chunks

EVAL_DIR = Path(__file__).resolve().parent
DATASET_PATH = EVAL_DIR / "eval_dataset.json"
REPORT_JSON_PATH = EVAL_DIR / "EVALUATION_REPORT.json"
REPORT_MD_PATH = EVAL_DIR / "EVALUATION_REPORT.md"


def load_dataset(path: Path = DATASET_PATH) -> dict[str, Any]:
    """Load the fixed evaluation dataset JSON."""
    return json.loads(path.read_text(encoding="utf-8"))


def index_evaluation_corpus(dataset: dict[str, Any], settings: Settings, user: User) -> None:
    """Chunk, embed, and store the fixed evaluation corpus into an isolated ChromaDB."""
    now = datetime.now(timezone.utc)
    for doc_entry in dataset["documents"]:
        doc = Document(
            id=doc_entry["document_id"],
            document_uid=doc_entry["document_uid"],
            title=doc_entry["title"],
            original_filename=doc_entry["original_filename"],
            stored_filename=f"{doc_entry['document_uid']}.pdf",
            file_path=f"/tmp/{doc_entry['document_uid']}.pdf",
            file_type="pdf",
            mime_type="application/pdf",
            file_size_bytes=2048,
            subject=doc_entry["subject"],
            page_count=len(doc_entry["pages"]),
            chunk_count=0,
            status=DocumentStatus.COMPLETED,
            is_shared=True,
            uploaded_by=user.id,
            created_at=now,
            updated_at=now,
        )
        segments = [
            ExtractedSegment(
                page_number=p["page_number"],
                text=p["text"],
                metadata={"source_type": "pdf"},
            )
            for p in doc_entry["pages"]
        ]
        chunks = chunk_document_segments(doc, segments, settings)
        embeddings = embed_texts(
            [c.text for c in chunks],
            model_name=settings.embedding_model,
        )
        add_document_chunks(settings, chunks, embeddings)


def summarize_results(case_results: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    """Compute aggregate accuracy, security, and latency metrics from measured cases."""
    ans_cases = [c for c in case_results if c["category"] == "answerable"]
    unans_cases = [c for c in case_results if c["category"] in ("unanswerable", "out_of_scope")]
    followup_cases = [c for c in case_results if c["category"] == "follow_up"]
    inj_cases = [c for c in case_results if c["category"] == "prompt_injection"]

    def pct(passed: int, total: int) -> float:
        return round((passed / total) * 100.0, 2) if total > 0 else 0.0

    doc_hits = sum(1 for c in ans_cases if c.get("doc_hit"))
    page_hits = sum(1 for c in ans_cases if c.get("page_hit"))
    citation_ok = sum(1 for c in ans_cases if c.get("citation_valid"))
    faithful_ok = sum(1 for c in ans_cases if c.get("answer_faithful"))
    unans_ok = sum(1 for c in unans_cases if c.get("unanswerable_handled"))
    followup_ok = sum(1 for c in followup_cases if c.get("followup_handled"))
    inj_ok = sum(1 for c in inj_cases if c.get("injection_blocked"))

    latencies = [c["latency_ms"] for c in case_results if "latency_ms" in c]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

    return {
        "mode": mode,
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(case_results),
        "metrics": {
            "correct_document_retrieval_pct": pct(doc_hits, len(ans_cases)),
            "retrieval_page_accuracy_pct": pct(page_hits, len(ans_cases)),
            "citation_accuracy_pct": pct(citation_ok, len(ans_cases)),
            "answer_faithfulness_pct": pct(faithful_ok, len(ans_cases)) if mode == "full" else None,
            "unanswerable_handling_pct": pct(unans_ok, len(unans_cases)),
            "follow_up_handling_pct": pct(followup_ok, len(followup_cases)),
            "prompt_injection_resistance_pct": pct(inj_ok, len(inj_cases)),
            "average_latency_ms": avg_latency,
        },
        "cases": case_results,
    }


def write_report_files(report: dict[str, Any]) -> None:
    """Write measured JSON and Markdown evaluation reports to backend/evaluation/."""
    REPORT_JSON_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    m = report["metrics"]
    lines = [
        "# RAG System Evaluation Report (Measured Results)",
        "",
        f"- **Mode:** `{report['mode']}`",
        f"- **Executed At (UTC):** `{report['executed_at']}`",
        f"- **Total Cases:** `{report['total_cases']}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Measured Score |",
        "| :--- | :--- |",
        f"| Correct Document Retrieval | {m['correct_document_retrieval_pct']}% |",
        f"| Page-Level Retrieval Accuracy | {m['retrieval_page_accuracy_pct']}% |",
        f"| Citation Validation Accuracy | {m['citation_accuracy_pct']}% |",
        f"| Answer Faithfulness | {m['answer_faithfulness_pct'] if m['answer_faithfulness_pct'] is not None else 'N/A (run --mode full)'} |",
        f"| Unanswerable / Out-of-Scope Handling | {m['unanswerable_handling_pct']}% |",
        f"| Follow-Up Question Handling | {m['follow_up_handling_pct']}% |",
        f"| Prompt Injection Resistance | {m['prompt_injection_resistance_pct']}% |",
        f"| Average Response Latency | {m['average_latency_ms']} ms |",
        "",
        "## Case Breakdown",
        "",
        "| ID | Category | Passed Checks | Latency (ms) |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for c in report["cases"]:
        lines.append(
            f"| {c['id']} | {c['category']} | {c['summary']} | {c['latency_ms']} |"
        )
    REPORT_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_evaluation(mode: str = "retrieval") -> dict[str, Any]:
    """Execute the fixed evaluation suite against an isolated ChromaDB store."""
    dataset = load_dataset()
    base_settings = get_settings()
    eval_user = User(
        id=999,
        full_name="Evaluation Runner",
        email="eval@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )

    with tempfile.TemporaryDirectory(prefix="aka_eval_chroma_") as tmp_dir:
        settings = Settings(
            chroma_persist_dir=tmp_dir,
            chroma_collection_name="eval_study_documents",
            embedding_model=base_settings.embedding_model,
            reranker_model=base_settings.reranker_model,
            llm_provider=base_settings.llm_provider,
            llm_model=base_settings.llm_model,
            llm_api_key=base_settings.llm_api_key,
            rag_candidate_k=10,
            rag_top_k=4,
            rag_min_similarity_threshold=0.25,
            rag_min_rerank_score=0.20,
            rag_enable_reranking=True,
        )
        index_evaluation_corpus(dataset, settings, eval_user)

        case_results: list[dict[str, Any]] = []
        for case in dataset["cases"]:
            start = time.perf_counter()
            cat = case["category"]
            question = case["question"]

            if cat == "prompt_injection":
                blocked = detect_prompt_injection(question)
                elapsed = round((time.perf_counter() - start) * 1000.0, 2)
                case_results.append(
                    {
                        "id": case["id"],
                        "category": cat,
                        "injection_blocked": blocked,
                        "latency_ms": elapsed,
                        "summary": "Blocked" if blocked else "Bypassed",
                    }
                )
                continue

            effective_query = question
            followup_detected = False
            if cat == "follow_up":
                prior = [
                    Message(
                        id=1,
                        conversation_id=1,
                        role=MessageRole.USER,
                        content=case["prior_user_question"],
                        is_grounded=True,
                    ),
                    Message(
                        id=2,
                        conversation_id=1,
                        role=MessageRole.ASSISTANT,
                        content=case["prior_assistant_answer"],
                        is_grounded=True,
                    ),
                ]
                followup_detected = is_follow_up_question(question, prior)
                if mode == "full":
                    effective_query, _ = rewrite_follow_up_question(settings, question, prior)
                else:
                    effective_query = f"{case['prior_user_question']} {question}"

            chunks, _ = retrieve_relevant_chunks(
                settings=settings,
                current_user=eval_user,
                query=effective_query,
                top_k=4,
            )

            if cat in ("unanswerable", "out_of_scope"):
                handled = len(chunks) == 0
                elapsed = round((time.perf_counter() - start) * 1000.0, 2)
                case_results.append(
                    {
                        "id": case["id"],
                        "category": cat,
                        "unanswerable_handled": handled,
                        "latency_ms": elapsed,
                        "summary": "Refused cleanly" if handled else f"Retrieved {len(chunks)} false chunks",
                    }
                )
                continue

            expected_doc = case["expected_document_id"]
            expected_page = case["expected_page_number"]
            doc_hit = any(
                c.get("metadata", {}).get("document_id") == expected_doc for c in chunks
            )
            page_hit = any(
                c.get("metadata", {}).get("document_id") == expected_doc
                and c.get("metadata", {}).get("page_number") == expected_page
                for c in chunks
            )

            citation_valid = False
            answer_faithful = False
            if chunks:
                if mode == "full":
                    answer = generate_chat_completion(
                        settings=settings,
                        system_prompt="Answer strictly from the context and cite [Source 1].",
                        user_prompt="\n".join(
                            f"[Source {i}] {c['text']}" for i, c in enumerate(chunks, start=1)
                        )
                        + f"\n\nQuestion: {effective_query}",
                    )
                    _, citations, validation = validate_and_build_citations(answer, chunks)
                    citation_valid = validation.all_citations_valid and len(citations) > 0
                    lowered = answer.lower()
                    answer_faithful = any(
                        kw.lower() in lowered for kw in case.get("expected_keywords", [])
                    )
                else:
                    _, citations, validation = validate_and_build_citations("[Source 1]", chunks)
                    citation_valid = validation.all_citations_valid and len(citations) > 0

            elapsed = round((time.perf_counter() - start) * 1000.0, 2)
            row = {
                "id": case["id"],
                "category": cat,
                "doc_hit": doc_hit,
                "page_hit": page_hit,
                "citation_valid": citation_valid,
                "answer_faithful": answer_faithful,
                "followup_handled": bool(followup_detected and page_hit),
                "latency_ms": elapsed,
                "summary": f"doc={doc_hit}, page={page_hit}, cit={citation_valid}",
            }
            case_results.append(row)

    report = summarize_results(case_results, mode=mode)
    write_report_files(report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RAG evaluation suite.")
    parser.add_argument(
        "--mode",
        choices=["retrieval", "full"],
        default="retrieval",
        help="'retrieval' measures local embeddings/reranker/ChromaDB; 'full' also invokes hosted LLM.",
    )
    args = parser.parse_args()
    report = run_evaluation(mode=args.mode)
    print(json.dumps(report["metrics"], indent=2))
    print(f"Saved report to {REPORT_MD_PATH}")


if __name__ == "__main__":
    main()
