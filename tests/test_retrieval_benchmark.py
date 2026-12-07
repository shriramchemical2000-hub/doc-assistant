import json

import pytest

from src.doc_assistant.rag.benchmark import load_benchmark_examples


def test_benchmark_anchors_resolve_to_current_chunk_ids(tmp_path):
    benchmark = tmp_path / "benchmark.json"
    benchmark.write_text(json.dumps([
        {
            "question": "Who owns document accuracy?",
            "evidence": [{
                "filename": "standard.txt",
                "snippet": "Document Owner maintains accuracy"
            }]
        }
    ]), encoding="utf-8")
    chunks = [
        {"id": 41, "filename": "standard.txt",
         "text": "Document Owner maintains accuracy and coordinates review."},
        {"id": 42, "filename": "other.txt",
         "text": "Document Owner maintains accuracy."},
    ]

    examples = load_benchmark_examples(benchmark, chunks)

    assert len(examples) == 1
    assert examples[0].question == "Who owns document accuracy?"
    assert examples[0].relevant_chunk_ids == frozenset({41})


def test_benchmark_rejects_unresolved_evidence_instead_of_skipping(tmp_path):
    benchmark = tmp_path / "benchmark.json"
    benchmark.write_text(json.dumps([
        {
            "question": "What is the review cycle?",
            "evidence": [{
                "filename": "standard.txt",
                "snippet": "review every 24 months"
            }]
        }
    ]), encoding="utf-8")

    with pytest.raises(ValueError, match="evidence was not found"):
        load_benchmark_examples(benchmark, [
            {"id": 1, "filename": "standard.txt", "text": "Review every 12 months."}
        ])


def test_benchmark_requires_evidence_labels(tmp_path):
    benchmark = tmp_path / "benchmark.json"
    benchmark.write_text(json.dumps([{"question": "A question", "evidence": []}]),
                         encoding="utf-8")

    with pytest.raises(ValueError, match="question and evidence"):
        load_benchmark_examples(benchmark, [])


def test_committed_demo_benchmark_resolves_against_sample_documents():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    benchmark_path = root / "sample_documents" / "retrieval_benchmark.json"
    sample_dir = root / "sample_documents"
    chunks = []
    for chunk_id, document_path in enumerate(sorted(sample_dir.glob("*.txt")), start=1):
        chunks.append({
            "id": chunk_id,
            "filename": document_path.name,
            "text": document_path.read_text(encoding="utf-8"),
        })

    examples = load_benchmark_examples(benchmark_path, chunks)

    assert len(examples) == 8
    assert all(example.relevant_chunk_ids for example in examples)
