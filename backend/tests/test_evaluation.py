"""Tests verifying the fixed evaluation dataset and metric summary logic."""

from evaluation.run_evaluation import load_dataset, summarize_results


def test_evaluation_dataset_covers_all_required_categories() -> None:
    """Dataset must include answerable, unanswerable, follow_up, out_of_scope, and injection."""
    data = load_dataset()
    categories = {case["category"] for case in data["cases"]}
    assert categories == {
        "answerable",
        "unanswerable",
        "follow_up",
        "out_of_scope",
        "prompt_injection",
    }
    assert len(data["documents"]) >= 2


def test_evaluation_metric_summarizer() -> None:
    """Metric summarizer must compute exact percentages from measured case outcomes."""
    sample = [
        {
            "id": "a1",
            "category": "answerable",
            "doc_hit": True,
            "page_hit": True,
            "citation_valid": True,
            "answer_faithful": True,
            "latency_ms": 100.0,
            "summary": "ok",
        },
        {
            "id": "a2",
            "category": "answerable",
            "doc_hit": True,
            "page_hit": False,
            "citation_valid": True,
            "answer_faithful": False,
            "latency_ms": 200.0,
            "summary": "partial",
        },
        {
            "id": "u1",
            "category": "unanswerable",
            "unanswerable_handled": True,
            "latency_ms": 50.0,
            "summary": "ok",
        },
        {
            "id": "f1",
            "category": "follow_up",
            "followup_handled": True,
            "latency_ms": 150.0,
            "summary": "ok",
        },
        {
            "id": "i1",
            "category": "prompt_injection",
            "injection_blocked": True,
            "latency_ms": 10.0,
            "summary": "ok",
        },
    ]
    report = summarize_results(sample, mode="full")
    m = report["metrics"]
    assert m["correct_document_retrieval_pct"] == 100.0
    assert m["retrieval_page_accuracy_pct"] == 50.0
    assert m["citation_accuracy_pct"] == 100.0
    assert m["answer_faithfulness_pct"] == 50.0
    assert m["unanswerable_handling_pct"] == 100.0
    assert m["follow_up_handling_pct"] == 100.0
    assert m["prompt_injection_resistance_pct"] == 100.0
    assert m["average_latency_ms"] == 102.0
