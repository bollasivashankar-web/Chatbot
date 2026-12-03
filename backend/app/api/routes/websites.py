import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException  # pyright: ignore[reportMissingImports, reportUnknownVariableType]

from app.repositories.chat_history_repository import ChatHistoryRepository
from app.repositories.website_repository import WebsiteRepository
from app.schemas.chat import ChatMessage
from app.schemas.website import WebsiteDeleteResponse, WebsiteSummary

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


def _database_error(error: Exception, action: str) -> HTTPException:
    logger.exception("Unable to %s", action)
    if getattr(error, "code", None) != "PGRST205":
        detail = DATABASE_UNAVAILABLE
    else:
        detail = CHAT_HISTORY_SCHEMA_MISSING if "chat_messages" in str(error) else DATABASE_SCHEMA_MISSING
    return HTTPException(status_code=503, detail=detail)


def _get_or_404(website_id: UUID) -> dict[str, object]:
    try:
        website = WebsiteRepository().get(str(website_id))
    except Exception as exc:
        raise _database_error(exc, f"get website {website_id}") from None
    if not website:
        raise HTTPException(status_code=404, detail="Website not found.")
    return website


@router.get("", response_model=list[WebsiteSummary])
def list_websites() -> list[dict[str, object]]:
    try:
        return WebsiteRepository().list()
    except Exception as exc:
        raise _database_error(exc, "list websites") from None


@router.get("/{website_id}", response_model=WebsiteSummary)
def get_website(website_id: UUID) -> dict[str, object]:
    return _get_or_404(website_id)


@router.get("/{website_id}/messages", response_model=list[ChatMessage])
def list_chat_messages(website_id: UUID) -> list[dict[str, object]]:
    _get_or_404(website_id)
    try:
        return ChatHistoryRepository().list_for_website(str(website_id))
    except Exception as exc:
        raise _database_error(exc, f"load chat history for website {website_id}") from None


@router.delete("/{website_id}", response_model=WebsiteDeleteResponse)
def delete_website(website_id: UUID) -> WebsiteDeleteResponse:
    try:
        deleted = WebsiteRepository().delete(str(website_id))
    except Exception as exc:
        raise _database_error(exc, f"delete website {website_id}") from None
    if not deleted:
        raise HTTPException(status_code=404, detail="Website not found.")
    return WebsiteDeleteResponse(id=str(website_id), deleted=True)
