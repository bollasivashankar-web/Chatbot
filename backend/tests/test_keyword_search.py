from app.repositories.chunk_repository import ChunkRepository
from app.services.keyword_search_service import KeywordSearchService


def test_keyword_search_falls_back_to_meaningful_terms(monkeypatch) -> None:
    row = {"chunk_id": "industry", "content": "Healthcare", "heading": None, "page_url": "https://example.com", "page_title": "Example"}
    monkeypatch.setattr(
        ChunkRepository,
        "keyword_search",
        lambda _self, _website_id, query, _count: [row] if query == "industries" else [],
    )

    assert KeywordSearchService().search("website-id", "What industries does this company serve?", 5) == [row]
