"""Build retrieval evaluation examples from human-labelled source evidence.

Evidence labels use stable filename + text anchors rather than database IDs, so
the benchmark remains usable when a document store is rebuilt and chunk IDs change.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable, Mapping

from .evaluation import RetrievalExample


def _normalise(value: str) -> str:
    return " ".join(str(value).casefold().split())


def load_benchmark_examples(
    benchmark_path: str | Path,
    chunks: Iterable[Mapping],
) -> list[RetrievalExample]:
    """Resolve labelled evidence anchors to the current store's chunk IDs.

    Each benchmark record contains a question and one or more evidence anchors
    with a filename and exact source-text snippet. Every anchor must resolve to
    at least one chunk; unresolved labels fail loudly instead of silently
    producing misleading evaluation scores.
    """
    path = Path(benchmark_path)
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("benchmark must contain a non-empty list of questions")

    chunk_rows = list(chunks)
    examples = []
    for index, record in enumerate(records, start=1):
        question = str(record.get("question", "")).strip()
        evidence = record.get("evidence", [])
        if not question or not evidence:
            raise ValueError(f"benchmark record {index} needs a question and evidence")

        relevant_ids: set[int] = set()
        for anchor in evidence:
            filename = _normalise(anchor.get("filename", ""))
            snippet = _normalise(anchor.get("snippet", ""))
            if not filename or not snippet:
                raise ValueError(f"benchmark record {index} has an incomplete evidence anchor")

            matches = [
                int(chunk["id"])
                for chunk in chunk_rows
                if _normalise(chunk.get("filename", "")) == filename
                and snippet in _normalise(chunk.get("text", ""))
            ]
            if not matches:
                raise ValueError(
                    f"benchmark record {index} evidence was not found: "
                    f"{anchor.get('filename')} / {anchor.get('snippet')}"
                )
            relevant_ids.update(matches)

        examples.append(RetrievalExample(question, frozenset(relevant_ids)))

    return examples
