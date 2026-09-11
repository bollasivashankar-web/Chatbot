from app.services.reranker_service import RerankedCandidate

NOT_FOUND = "I couldn't find that information on this website."


class RelevanceService:
    def is_relevant(self, candidates: list[RerankedCandidate], threshold: float) -> bool:
        return bool(candidates) and candidates[0].score >= threshold
