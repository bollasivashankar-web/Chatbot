import asyncio
from types import SimpleNamespace

import pytest

from app.services import llm_service


class FakeResponse:
    ok = True
    status_code = 200

    def json(self) -> dict[str, object]:
        return {"candidates": [{"content": {"parts": [{"text": "Grounded answer."}]}}]}


def test_gemini_response_is_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(
            llm_provider="gemini",
            gemini_api_key="configured",
            gemini_model="gemini-flash-latest",
            llm_timeout_seconds=30,
        ),
    )
    monkeypatch.setattr(llm_service.requests, "post", lambda *_args, **_kwargs: FakeResponse())

    answer = asyncio.run(llm_service.LLMService().answer("What is this?", "Website content."))

    assert answer == "Grounded answer."


def test_gemini_timeout_is_reported_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(
            llm_provider="gemini",
            gemini_api_key="configured",
            gemini_model="gemini-3.6-flash",
            llm_timeout_seconds=45,
        ),
    )

    def raise_timeout(*_args: object, **_kwargs: object) -> None:
        raise llm_service.requests.Timeout()

    monkeypatch.setattr(llm_service.requests, "post", raise_timeout)

    with pytest.raises(llm_service.AIProviderTimeoutError, match="Gemini did not respond"):
        asyncio.run(llm_service.LLMService().answer("What is this?", "Website content."))


def test_gemini_retries_a_temporary_server_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_wait(_: float) -> None:
        return None

    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(llm_provider="gemini", gemini_api_key="configured", gemini_model="test-model", llm_timeout_seconds=30),
    )
    responses = iter((SimpleNamespace(status_code=503), FakeResponse()))
    monkeypatch.setattr(llm_service.requests, "post", lambda *_args, **_kwargs: next(responses))
    monkeypatch.setattr(llm_service.asyncio, "sleep", no_wait)

    assert asyncio.run(llm_service.LLMService().answer("What is this?", "Website content.")) == "Grounded answer."


def test_general_answer_is_labeled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(llm_provider="gemini", gemini_api_key="configured", gemini_model="test-model", llm_timeout_seconds=30),
    )
    monkeypatch.setattr(llm_service.requests, "post", lambda *_args, **_kwargs: FakeResponse())

    assert asyncio.run(llm_service.LLMService().answer_general("What should I do?")) == "General AI guidance (not verified against the website):\nGrounded answer."
