from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class HybridCandidate:
    chunk_id: str
    content: str
    heading: str | None
    page_url: str
    page_title: str | None
    score: float


class HybridSearchService:
    """Merges ranked lists using Reciprocal Rank Fusion (RRF)."""

    def merge(
        self,
        vector_results: list[dict[str, Any]],
        keyword_results: list[dict[str, Any]],
        rrf_k: int,
        limit: int,
    ) -> list[HybridCandidate]:
        merged: dict[str, dict[str, Any]] = {}
        for results in (vector_results, keyword_results):
            for rank, item in enumerate(results, start=1):
                chunk_id = item["chunk_id"]
                record = merged.setdefault(chunk_id, {**item, "score": 0.0})
                record["score"] = float(record["score"]) + 1.0 / (rrf_k + rank)
        return [
            HybridCandidate(
                chunk_id=str(item["chunk_id"]),
                content=str(item["content"]),
                heading=item.get("heading"),
                page_url=str(item["page_url"]),
                page_title=item.get("page_title"),
                score=float(item["score"]),
            )
            for item in sorted(merged.values(), key=lambda item: float(item["score"]), reverse=True)[:limit]
        ]
