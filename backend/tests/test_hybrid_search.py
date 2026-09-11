from app.services.hybrid_search_service import HybridSearchService
from app.services.relevance_service import RelevanceService
from app.services.reranker_service import RerankedCandidate


def _row(chunk_id: str) -> dict:
    return {
        "chunk_id": chunk_id,
        "content": f"content {chunk_id}",
        "heading": None,
        "page_url": "https://example.com",
        "page_title": "Example",
        "similarity": 0.95,
    }


def test_rrf_merges_without_duplicate_chunks() -> None:
    candidates = HybridSearchService().merge([_row("a"), _row("b")], [_row("b"), _row("c")], rrf_k=60, limit=20)
    assert [candidate.chunk_id for candidate in candidates] == ["b", "a", "c"]


def test_relevance_guard_requires_threshold() -> None:
    candidates = HybridSearchService().merge([_row("a")], [], rrf_k=60, limit=20)
    reranked = [RerankedCandidate(candidates[0], score=-0.1)]
    assert not RelevanceService().is_relevant(reranked, 0.0)
