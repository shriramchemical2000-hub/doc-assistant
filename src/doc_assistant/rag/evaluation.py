"""Offline retrieval evaluation helpers for the document assistant.

The evaluator measures ranking quality against human-labelled relevant chunk IDs.
It intentionally does not call an LLM or modify the production retrieval ranking.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class RetrievalExample:
    """One labelled retrieval query and its relevant source chunk IDs."""

    question: str
    relevant_chunk_ids: frozenset[int]


def evaluate_retriever(retriever, examples: Iterable[RetrievalExample], k: int = 5) -> dict:
    """Evaluate a retriever with Recall@k, HitRate@k and mean reciprocal rank.

    Recall@k is averaged per query over all labelled relevant chunks.
    MRR uses the rank of the first relevant result. Queries with no relevant
    result contribute zero to both ranking metrics.
    """
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer")

    cases = list(examples)
    if not cases:
        raise ValueError("at least one retrieval example is required")

    per_query = []
    recalls = []
    reciprocal_ranks = []
    hits = []

    for example in cases:
        relevant = set(example.relevant_chunk_ids)
        if not relevant:
            raise ValueError("each example must contain at least one relevant chunk ID")

        results = retriever.search(example.question, top_k=k)
        retrieved_ids = [hit.chunk_id for hit in results]
        relevant_retrieved = relevant.intersection(retrieved_ids)
        recall = len(relevant_retrieved) / len(relevant)

        first_rank = next(
            (rank for rank, chunk_id in enumerate(retrieved_ids, start=1)
             if chunk_id in relevant),
            None,
        )
        reciprocal_rank = 1.0 / first_rank if first_rank is not None else 0.0
        hit = bool(relevant_retrieved)

        recalls.append(recall)
        reciprocal_ranks.append(reciprocal_rank)
        hits.append(float(hit))
        per_query.append({
            "question": example.question,
            "retrieved_chunk_ids": retrieved_ids,
            "relevant_chunk_ids": sorted(relevant),
            "recall_at_k": recall,
            "reciprocal_rank": reciprocal_rank,
            "hit_at_k": hit,
        })

    count = len(cases)
    return {
        "k": k,
        "evaluated_queries": count,
        "recall_at_k": sum(recalls) / count,
        "mean_reciprocal_rank": sum(reciprocal_ranks) / count,
        "hit_rate_at_k": sum(hits) / count,
        "per_query": per_query,
    }
