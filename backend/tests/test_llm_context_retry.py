import asyncio

from app.services.llm_service import EVIDENCE_RETRY_PROMPT, LLMService
from app.services.relevance_service import NOT_FOUND


def test_context_answer_retries_a_false_not_found(monkeypatch: object) -> None:
    service = LLMService()
    calls: list[str | None] = []

    async def fake_answer(_question: str, _context: str, prompt: str | None = None) -> str:
        calls.append(prompt)
        return NOT_FOUND if len(calls) == 1 else "Grounded answer."

    getattr(monkeypatch, "setattr")(service, "answer", fake_answer)

    assert asyncio.run(service.answer_from_context("What is RAG?", "RAG evidence.")) == "Grounded answer."
    assert calls == [None, EVIDENCE_RETRY_PROMPT]
