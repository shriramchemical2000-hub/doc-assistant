from src.doc_assistant.rag.retriever import Retriever


class FakeEmbedder:
    def encode(self, texts):
        return [[1.0, 0.0] for _ in texts]


class FakeStore:
    def search_chunks(self, query_vector, top_k):
        return [
            {
                "id": 1,
                "text": "General office conduct and attendance requirements.",
                "filename": "handbook.docx",
                "page": 1,
                "score": 0.20,
            },
            {
                "id": 2,
                "text": "Eligible full-time employees receive 20 days of annual leave per leave year.",
                "filename": "handbook.docx",
                "page": 1,
                "score": 0.08,
            },
        ][:top_k]


def test_hybrid_retrieval_ranks_exact_policy_passage_first():
    retriever = Retriever(FakeStore(), FakeEmbedder())

    hits = retriever.search(
        "How many days of annual leave does an eligible full-time employee receive?",
        top_k=2,
    )

    assert hits[0].chunk_id == 2
    assert hits[0].score > hits[1].score
    assert hits[0].score > 0.18


from src.doc_assistant.rag.evaluation import RetrievalExample, evaluate_retriever


class OrderedRetriever:
    def __init__(self, results_by_question):
        self.results_by_question = results_by_question

    def search(self, question, top_k):
        return self.results_by_question[question][:top_k]


def _hit(chunk_id):
    from src.doc_assistant.rag.retriever import SearchHit
    return SearchHit(chunk_id=chunk_id, text="", metadata={}, score=1.0)


def test_retrieval_evaluation_reports_recall_mrr_and_hit_rate():
    retriever = OrderedRetriever({
        "first": [_hit(9), _hit(2), _hit(3)],
        "second": [_hit(8), _hit(7)],
    })
    examples = [
        RetrievalExample("first", frozenset({2, 3})),
        RetrievalExample("second", frozenset({4})),
    ]

    report = evaluate_retriever(retriever, examples, k=3)

    assert report["evaluated_queries"] == 2
    assert report["recall_at_k"] == 0.5
    assert report["mean_reciprocal_rank"] == 0.25
    assert report["hit_rate_at_k"] == 0.5
    assert report["per_query"][0]["reciprocal_rank"] == 0.5
    assert report["per_query"][1]["hit_at_k"] is False


def test_retrieval_evaluation_works_with_hybrid_retriever():
    retriever = Retriever(FakeStore(), FakeEmbedder())
    report = evaluate_retriever(
        retriever,
        [RetrievalExample(
            "How many days of annual leave does an eligible full-time employee receive?",
            frozenset({2}),
        )],
        k=2,
    )

    assert report["recall_at_k"] == 1.0
    assert report["mean_reciprocal_rank"] == 1.0


def test_retrieval_evaluation_rejects_invalid_inputs():
    retriever = OrderedRetriever({"q": [_hit(1)]})

    import pytest
    with pytest.raises(ValueError, match="positive integer"):
        evaluate_retriever(retriever, [RetrievalExample("q", frozenset({1}))], k=0)
    with pytest.raises(ValueError, match="at least one"):
        evaluate_retriever(retriever, [], k=1)
    with pytest.raises(ValueError, match="relevant chunk ID"):
        evaluate_retriever(retriever, [RetrievalExample("q", frozenset())], k=1)
