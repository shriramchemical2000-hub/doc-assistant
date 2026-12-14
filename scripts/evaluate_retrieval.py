"""Run the labelled retrieval benchmark against the fictional demo corpus.

Usage: python scripts/evaluate_retrieval.py --top-k 5
The script builds an isolated temporary index; it never changes the app database.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from config import get_settings
from src.doc_assistant.ingestion.loader import load_uploaded_file
from src.doc_assistant.rag.benchmark import load_benchmark_examples
from src.doc_assistant.rag.chunking import chunk_pages
from src.doc_assistant.rag.embeddings import SentenceTransformerEmbedder
from src.doc_assistant.rag.evaluation import evaluate_retriever
from src.doc_assistant.rag.retriever import Retriever
from src.doc_assistant.storage.sqlite_store import SQLiteStore


def run_benchmark(root: Path, top_k: int = 5) -> dict:
    """Index the committed fictional corpus and return deterministic metrics."""
    if top_k < 1:
        raise ValueError("top_k must be at least 1")

    settings = get_settings()
    sample_dir = root / "sample_documents"
    files = sorted(sample_dir.glob("*.txt"))
    if not files:
        raise FileNotFoundError(f"No sample TXT documents found in {sample_dir}")

    prepared = []
    all_chunks = []
    for path in files:
        pages = load_uploaded_file(path.name, path.read_bytes())
        chunks = chunk_pages(
            pages, chunk_size=settings.chunk_size,
            overlap=settings.chunk_overlap, filename=path.name,
        )
        if chunks:
            prepared.append((path.name, chunks))
            all_chunks.extend(chunks)

    if not all_chunks:
        raise ValueError("Sample documents produced no searchable chunks")

    embedder = SentenceTransformerEmbedder(settings.embedding_model)
    vectors = embedder.encode([chunk.text for chunk in all_chunks])

    with tempfile.TemporaryDirectory(prefix="documind-retrieval-") as temp_dir:
        store = SQLiteStore(str(Path(temp_dir) / "benchmark.db"))
        offset = 0
        for filename, chunks in prepared:
            end = offset + len(chunks)
            store.add_document(filename, chunks, vectors[offset:end])
            offset = end

        benchmark_path = sample_dir / "retrieval_benchmark.json"
        examples = load_benchmark_examples(benchmark_path, store.list_chunks())
        report = evaluate_retriever(Retriever(store, embedder), examples, k=top_k)

    report["corpus_documents"] = len(prepared)
    report["corpus_chunks"] = len(all_chunks)
    report["benchmark_file"] = str(benchmark_path.relative_to(root))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=5, help="Number of retrieved passages to evaluate")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = run_benchmark(root, top_k=args.top_k)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
