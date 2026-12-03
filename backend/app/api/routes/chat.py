import asyncio
import logging

from fastapi import APIRouter, HTTPException  # pyright: ignore[reportMissingImports, reportUnknownVariableType]

from app.core.config import get_settings
from app.repositories.chat_history_repository import ChatHistoryRepository
from app.repositories.website_repository import WebsiteRepository
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.common import RetrievalInfo
from app.services.context_builder import ContextBuilder
from app.services.embedding_service import get_embedding_service
from app.services.hybrid_search_service import HybridSearchService
from app.services.keyword_search_service import KeywordSearchService
from app.services.llm_service import LLMService
from app.services.relevance_service import RelevanceService, is_not_found
from app.services.reranker_service import get_reranker_service
from app.services.vector_search_service import VectorSearchService

logger = logging.getLogger(__name__)
router: APIRouter = APIRouter(prefix="/api", tags=["chat"])  # pyright: ignore[reportUnknownVariableType]


@router.post("/chat", response_model=ChatResponse)  # pyright: ignore[reportUnknownMemberType, reportUntypedFunctionDecorator]
async def chat(payload: ChatRequest) -> ChatResponse:
    website_id = str(payload.website_id)
    try:
        website = await asyncio.to_thread(WebsiteRepository().get, website_id)
    except Exception:
        logger.exception("Unable to load website %s", website_id)
        raise HTTPException(status_code=503, detail="The Supabase database is unavailable. Try again shortly.") from None
    if not website:
        raise HTTPException(status_code=404, detail="Website not found. Select an available website and try again.")
    settings = get_settings()
    try:
        embedding = await asyncio.to_thread(get_embedding_service().embed_query, payload.question)
        vector, keyword = await asyncio.gather(
            asyncio.to_thread(VectorSearchService().search, website_id, embedding, settings.vector_top_k),
            asyncio.to_thread(KeywordSearchService().search, website_id, payload.question, settings.keyword_top_k),
        )
        candidates = HybridSearchService().merge(vector, keyword, settings.rrf_k, 20)
        reranked = get_reranker_service().rerank(payload.question, candidates, settings.rerank_top_k)
        retrieval = RetrievalInfo(candidates_count=len(candidates), reranked_count=len(reranked), top_score=reranked[0].score if reranked else None)
        llm = LLMService()
        answer, sources = "", []
        if RelevanceService().is_relevant(reranked, settings.relevance_threshold):
            context, sources = ContextBuilder().build(reranked)
            answer = await llm.answer_from_context(payload.question, context)
        if not answer or is_not_found(answer):
            answer, sources = await llm.answer_general(payload.question), []
        await asyncio.to_thread(
            ChatHistoryRepository().save_exchange,
            website_id=website_id,
            question=payload.question,
            answer=answer,
            sources=[source.model_dump(mode="json") for source in sources],
        )
        return ChatResponse(answer=answer, sources=sources, retrieval=retrieval)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception:
        logger.exception("Chat failed for website %s", website_id)
        raise HTTPException(status_code=502, detail="Unable to answer that question right now.") from None
