import asyncio
from typing import Any, cast

import requests

OpenAIClient: Any = None

try:
    from openai import AsyncOpenAI as OpenAIClient  # pyright: ignore[reportMissingImports, reportUnknownVariableType]
except ImportError:  # pragma: no cover
    OpenAIClient = None

from app.core.config import get_settings
from app.services.relevance_service import NOT_FOUND, is_not_found

SYSTEM_PROMPT = (
    "You are a website-specific AI assistant. Answer only using the provided website context. "
    "Do not use outside knowledge, guess, or invent facts. If evidence is insufficient, reply exactly: "
    "I couldn't find that information on this website. If the context is related but does not establish the "
    "question's exact premise, state the related evidence and clearly explain that limitation. If sources conflict, mention the conflict. "
    "Be concise and do not claim to have visited pages beyond the context."
)
GENERAL_PROMPT = (
    "You are a helpful general AI assistant. No verified website evidence is available for this question. "
    "Give useful general guidance, but do not invent company-specific facts such as addresses, prices, policies, "
    "contacts, or availability. For an unverified company-specific fact, say that it cannot be confirmed and suggest "
    "checking the company's official contact channel. Do not claim that information came from the website."
)
EVIDENCE_RETRY_PROMPT = (
    "Answer the question directly using only the supplied website evidence. The evidence explicitly addresses the question. "
    "Summarize it accurately. Never say the information is unavailable when the evidence discusses the requested concept."
)


class InsufficientCreditsError(RuntimeError):
    """Raised when OpenAI rejects a request because API funds or quota are exhausted."""


class InvalidOpenAIKeyError(RuntimeError):
    """Raised when OpenAI rejects the configured API key."""


class AIProviderTimeoutError(RuntimeError):
    """Raised when the configured AI provider does not respond in time."""


class ModelUnavailableError(RuntimeError):
    """Raised when the provider does not permit the configured model."""


def _is_credit_or_quota_error(error: Exception) -> bool:
    body = getattr(error, "body", None)
    code = body.get("code") if isinstance(body, dict) else None
    message = str(error).lower()
    return (
        getattr(error, "status_code", None) == 429
        and code in {"insufficient_quota", "credit_balance_exhausted"}
    ) or any(
        phrase in message
        for phrase in (
            "insufficient_quota",
            "credit_balance_exhausted",
            "exceeded your current quota",
            "insufficient credits",
        )
    )


def _is_authentication_error(error: Exception) -> bool:
    body = getattr(error, "body", None)
    code = body.get("code") if isinstance(body, dict) else None
    return getattr(error, "status_code", None) == 401 or code == "invalid_api_key"


def _is_timeout_error(error: Exception) -> bool:
    return isinstance(error, TimeoutError) or type(error).__name__ == "APITimeoutError"


def _is_model_unavailable_error(error: Exception) -> bool:
    return getattr(error, "status_code", None) in {403, 404, 410}


class LLMService:
    async def answer(self, question: str, context: str, system_prompt: str = SYSTEM_PROMPT) -> str:
        settings = get_settings()
        if getattr(settings, "llm_provider", "openai").lower() == "gemini":
            return await self._answer_with_gemini(question, context, system_prompt)

        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured. Add it to backend/.env to generate answers.")
        if OpenAIClient is None:
            raise RuntimeError("OpenAI client is not available. Install the openai package to generate answers.")

        client: Any = OpenAIClient(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url or None,
            timeout=settings.llm_timeout_seconds,
            max_retries=0,
        )
        try:
            completion: Any = await client.chat.completions.create(
                model=settings.openai_model,
                temperature=0,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Website context:\n{context}\n\nQuestion: {question}"},
                ],
            )
        except Exception as exc:
            if _is_model_unavailable_error(exc):
                raise ModelUnavailableError(
                    "The configured AI model is unavailable for this provider. Select an active model your API key can access, then restart the backend."
                ) from None
            if _is_timeout_error(exc):
                raise AIProviderTimeoutError(
                    "The configured AI provider did not respond in time. Try again later or select another available model."
                ) from None
            if _is_authentication_error(exc):
                raise InvalidOpenAIKeyError(
                    "The configured API key is invalid. Replace OPENAI_API_KEY in backend/.env with a valid provider API key, then restart the backend."
                ) from None
            if _is_credit_or_quota_error(exc):
                raise InsufficientCreditsError(
                    "Insufficient API credits or quota. Add credits or increase the provider account's limit, then try again."
                ) from None
            raise RuntimeError(
                "The configured AI provider could not complete this request. Try again later or verify the provider, model, and account settings."
            ) from None

        answer_text: Any = completion.choices[0].message.content
        return cast(str, answer_text or NOT_FOUND)

    async def answer_from_context(self, question: str, context: str) -> str:
        answer = await self.answer(question, context)
        return answer if not is_not_found(answer) else await self.answer(question, context, EVIDENCE_RETRY_PROMPT)

    async def answer_general(self, question: str) -> str:
        answer = await self.answer(question, "", GENERAL_PROMPT)
        return f"General AI guidance (not verified against the website):\n{answer}"

    async def _answer_with_gemini(self, question: str, context: str, system_prompt: str) -> str:
        settings = get_settings()
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured. Add it to backend/.env to generate answers.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": f"Website context:\n{context}\n\nQuestion: {question}"}]}],
            "generationConfig": {"temperature": 0},
        }
        try:
            for attempt in range(2):
                response = await asyncio.to_thread(
                    requests.post,
                    url,
                    headers={"x-goog-api-key": settings.gemini_api_key},
                    json=payload,
                    timeout=settings.llm_timeout_seconds,
                )
                if response.status_code < 500 or attempt == 1:
                    break
                await asyncio.sleep(1)
        except requests.Timeout:
            raise AIProviderTimeoutError(
                "Gemini did not respond in time. Please try the question again."
            ) from None
        except requests.RequestException:
            raise RuntimeError("Unable to reach Gemini. Check your internet connection and try again.") from None
        if response.status_code == 429:
            raise InsufficientCreditsError("Gemini API quota is exhausted. Check your Gemini API billing and quota, then try again.")
        if response.status_code in {400, 401, 403}:
            raise RuntimeError("Gemini rejected the request. Verify GEMINI_API_KEY and that the Generative Language API is enabled for its project.")
        if not response.ok:
            raise RuntimeError(f"Gemini could not generate an answer (HTTP {response.status_code}). Try again later.")

        try:
            data = response.json()
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        except (IndexError, TypeError, ValueError):
            raise RuntimeError("Gemini returned an unreadable response. Please try again later.") from None
        answer = "".join(part.get("text", "") for part in parts).strip()
        return answer or NOT_FOUND
