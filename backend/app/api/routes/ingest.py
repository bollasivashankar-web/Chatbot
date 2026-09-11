import asyncio
import logging
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.repositories.website_repository import WebsiteRepository
from app.schemas.ingest import IngestRequest, IngestResponse
from app.services.ingestion_service import IngestionService
from app.utils.url_utils import normalize_url

router = APIRouter(prefix="/api/websites", tags=["ingestion"])
logger = logging.getLogger(__name__)
DATABASE_SCHEMA_MISSING = (
    "The Supabase database schema is missing. Run "
    "supabase/migrations/202609100001_website_ai_chatbot.sql in the Supabase SQL Editor."
)


@router.post("/ingest", response_model=IngestResponse, status_code=202)
async def ingest_website(
    payload: IngestRequest,
    background_tasks: BackgroundTasks,
) -> IngestResponse:
    try:
        url = str(payload.url)
        normalized = normalize_url(url)
        website = await asyncio.to_thread(
            WebsiteRepository().create_or_get,
            base_url=url,
            normalized_url=normalized,
            domain=urlparse(normalized).netloc,
        )
        background_tasks.add_task(IngestionService().ingest, website["id"])
        return IngestResponse(website_id=website["id"], normalized_url=normalized, status=website["status"], processing_step=website.get("processing_step"))
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unable to queue website ingestion")
        detail = (
            DATABASE_SCHEMA_MISSING
            if getattr(exc, "code", None) == "PGRST205"
            else (
                "The Supabase database is unavailable. Verify SUPABASE_URL and "
                "the server-only SUPABASE_KEY in backend/.env, then restart the backend."
            )
        )
        raise HTTPException(
            status_code=503,
            detail=detail,
        ) from None
