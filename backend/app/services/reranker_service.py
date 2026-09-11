from dataclasses import dataclass
from functools import lru_cache
from app.services.hybrid_search_service import HybridCandidate


@dataclass(frozen=True)
class RerankedCandidate:
    candidate: HybridCandidate
    score: float


class RerankerService:
    """Keeps the hybrid-search order produced by reciprocal-rank fusion."""

    def rerank(self, _question: str, candidates: list[HybridCandidate], limit: int) -> list[RerankedCandidate]:
        return [RerankedCandidate(candidate, candidate.score) for candidate in candidates[:limit]]


@lru_cache
def get_reranker_service() -> RerankerService:
    return RerankerService()
