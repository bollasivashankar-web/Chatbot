from app.services.hybrid_search_service import HybridCandidate
from app.services.reranker_service import RerankerService


def test_reranker_keeps_the_hybrid_order_and_limit() -> None:
    first = HybridCandidate("first", "body", None, "https://example.com/first", "Example", 0.9)
    second = HybridCandidate("second", "body", None, "https://example.com/second", "Example", 0.8)

    result = RerankerService().rerank("question", [first, second], 1)

    assert [(item.candidate.chunk_id, item.score) for item in result] == [("first", 0.9)]
