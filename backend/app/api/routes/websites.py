import logging
from typing import Any, Protocol, cast

from fastapi import APIRouter as _APIRouter, HTTPException as _HTTPException  # pyright: ignore[reportMissingImports, reportUnknownVariableType]

from app.repositories.chat_history_repository import ChatHistoryRepository
from app.repositories.website_repository import WebsiteRepository
from app.schemas.chat import ChatMessage
from app.schemas.website import WebsiteDeleteResponse, WebsiteSummary

APIRouter: Any = cast(Any, _APIRouter)
HTTPException: Any = cast(Any, _HTTPException)

router: Any = APIRouter(prefix="/api/websites", tags=["websites"])
logger = logging.getLogger(__name__)

DATABASE_UNAVAILABLE = (
    "The Supabase database is unavailable. Verify SUPABASE_URL and the "
    "server-only SUPABASE_KEY in backend/.env, then restart the backend."
)
DATABASE_SCHEMA_MISSING = (
    "The Supabase database schema is missing. Run "
    "supabase/migrations/202609100001_website_ai_chatbot.sql in the Supabase SQL Editor."
)
CHAT_HISTORY_SCHEMA_MISSING = (
    "The chat history schema is missing. Run "
    "supabase/migrations/20260911100548_website_chat_history.sql in the Supabase SQL Editor."
)


def _database_error_detail(error: Exception) -> str:
    if getattr(error, "code", None) != "PGRST205":
        return DATABASE_UNAVAILABLE
    return CHAT_HISTORY_SCHEMA_MISSING if "chat_messages" in str(error) else DATABASE_SCHEMA_MISSING


class _WebsiteRepository(Protocol):
    def list(self) -> list[dict[str, Any]]: ...

    def get(self, website_id: str) -> dict[str, Any] | None: ...

    def delete(self, website_id: str) -> bool: ...


def _repository() -> _WebsiteRepository:
    return cast(_WebsiteRepository, WebsiteRepository())


@router.get("", response_model=list[WebsiteSummary])
def list_websites() -> list[dict[str, Any]]:
    try:
        return _repository().list()
    except Exception as exc:
        logger.exception("Unable to list websites")
        raise HTTPException(status_code=503, detail=_database_error_detail(exc)) from None


@router.get("/{website_id}", response_model=WebsiteSummary)
def get_website(website_id: str) -> dict[str, Any]:
    try:
        website = _repository().get(website_id)
    except Exception as exc:
        logger.exception("Unable to get website %s", website_id)
        raise HTTPException(status_code=503, detail=_database_error_detail(exc)) from None
    if not website:
        raise HTTPException(status_code=404, detail="Website not found.")
    return website


@router.get("/{website_id}/messages", response_model=list[ChatMessage])
def list_chat_messages(website_id: str) -> list[dict[str, object]]:
    if not _repository().get(website_id):
        raise HTTPException(status_code=404, detail="Website not found.")
    try:
        return ChatHistoryRepository().list_for_website(website_id)
    except Exception as exc:
        logger.exception("Unable to load chat history for website %s", website_id)
        raise HTTPException(status_code=503, detail=_database_error_detail(exc)) from None


@router.delete("/{website_id}", response_model=WebsiteDeleteResponse)
def delete_website(website_id: str) -> WebsiteDeleteResponse:
    try:
        deleted = _repository().delete(website_id)
    except Exception as exc:
        logger.exception("Unable to delete website %s", website_id)
        raise HTTPException(status_code=503, detail=_database_error_detail(exc)) from None
    if not deleted:
        raise HTTPException(status_code=404, detail="Website not found.")
    return WebsiteDeleteResponse(id=website_id, deleted=True)
