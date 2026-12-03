from app.services.reranker_service import RerankedCandidate

NOT_FOUND = "I couldn't find that information on this website."


def is_not_found(answer: str) -> bool:
    """Models echo the refusal with small drifts (curly quote, missing period, whitespace)."""
    return answer.strip().replace("’", "'").rstrip(".") == NOT_FOUND.rstrip(".")


class RelevanceService:
    def is_relevant(self, candidates: list[RerankedCandidate], threshold: float) -> bool:
        return bool(candidates) and candidates[0].score >= threshold
