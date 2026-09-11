import asyncio
from types import SimpleNamespace

import pytest

from app.services import llm_service


class CreditError(Exception):
    status_code = 429
    body = {"code": "credit_balance_exhausted"}


class AuthenticationError(Exception):
    status_code = 401
    body = {"code": "invalid_api_key"}


class ProviderTimeoutError(TimeoutError):
    pass


class ModelUnavailableProviderError(Exception):
    status_code = 410


class FakeCompletions:
    async def create(self, **_: object) -> None:
        raise CreditError("credit_balance_exhausted")


class FakeClient:
    chat = SimpleNamespace(completions=FakeCompletions())


def test_credit_exhaustion_is_reported_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_service, "OpenAIClient", lambda **_: FakeClient())
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(openai_api_key="configured", openai_base_url="", openai_model="test-model", llm_timeout_seconds=30),
    )

    with pytest.raises(llm_service.InsufficientCreditsError, match="Insufficient API credits or quota"):
        asyncio.run(llm_service.LLMService().answer("What services do you offer?", "Website content."))


def test_invalid_key_is_reported_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    class InvalidKeyCompletions:
        async def create(self, **_: object) -> None:
            raise AuthenticationError("invalid_api_key")

    class InvalidKeyClient:
        chat = SimpleNamespace(completions=InvalidKeyCompletions())

    monkeypatch.setattr(llm_service, "OpenAIClient", lambda **_: InvalidKeyClient())
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(openai_api_key="configured", openai_base_url="", openai_model="test-model", llm_timeout_seconds=30),
    )

    with pytest.raises(llm_service.InvalidOpenAIKeyError, match="configured API key is invalid"):
        asyncio.run(llm_service.LLMService().answer("What services do you offer?", "Website content."))


def test_provider_timeout_is_reported_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    class TimeoutCompletions:
        async def create(self, **_: object) -> None:
            raise ProviderTimeoutError()

    class TimeoutClient:
        chat = SimpleNamespace(completions=TimeoutCompletions())

    monkeypatch.setattr(llm_service, "OpenAIClient", lambda **_: TimeoutClient())
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(openai_api_key="configured", openai_base_url="", openai_model="test-model", llm_timeout_seconds=30),
    )

    with pytest.raises(llm_service.AIProviderTimeoutError, match="did not respond in time"):
        asyncio.run(llm_service.LLMService().answer("What services do you offer?", "Website content."))


def test_unavailable_model_is_reported_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    class UnavailableCompletions:
        async def create(self, **_: object) -> None:
            raise ModelUnavailableProviderError()

    class UnavailableClient:
        chat = SimpleNamespace(completions=UnavailableCompletions())

    monkeypatch.setattr(llm_service, "OpenAIClient", lambda **_: UnavailableClient())
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(openai_api_key="configured", openai_base_url="", openai_model="test-model", llm_timeout_seconds=30),
    )

    with pytest.raises(llm_service.ModelUnavailableError, match="model is unavailable"):
        asyncio.run(llm_service.LLMService().answer("What services do you offer?", "Website content."))


def test_unknown_provider_failure_is_not_returned_as_a_generic_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class ProviderFailureCompletions:
        async def create(self, **_: object) -> None:
            raise RuntimeError("provider failed")

    class ProviderFailureClient:
        chat = SimpleNamespace(completions=ProviderFailureCompletions())

    monkeypatch.setattr(llm_service, "OpenAIClient", lambda **_: ProviderFailureClient())
    monkeypatch.setattr(
        llm_service,
        "get_settings",
        lambda: SimpleNamespace(openai_api_key="configured", openai_base_url="", openai_model="test-model", llm_timeout_seconds=30),
    )

    with pytest.raises(RuntimeError, match="configured AI provider could not complete"):
        asyncio.run(llm_service.LLMService().answer("What services do you offer?", "Website content."))
