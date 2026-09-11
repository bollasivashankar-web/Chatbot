import asyncio
import logging
from typing import Any, Callable, cast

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
from app.services.relevance_service import NOT_FOUND, RelevanceService
from app.services.reranker_service import get_reranker_service
from app.services.vector_search_service import VectorSearchService

logger = logging.getLogger(__name__)
router: APIRouter = APIRouter(prefix="/api", tags=["chat"])  # pyright: ignore[reportUnknownVariableType]


@router.post("/chat", response_model=ChatResponse)  # pyright: ignore[reportUnknownMemberType, reportUntypedFunctionDecorator]
async def chat(payload: ChatRequest) -> ChatResponse:
    if not WebsiteRepository().get(payload.website_id):
        raise HTTPException(status_code=404, detail="Website not found. Select an available website and try again.")
    settings = get_settings()
    try:
        embedding = await asyncio.to_thread(get_embedding_service().embed_query, payload.question)
        vector_search = cast(
            Callable[[str, list[float], int], list[dict[str, object]]],
            getattr(VectorSearchService(), "search"),
        )
        keyword_search = cast(
            Callable[[str, str, int], list[dict[str, object]]],
            getattr(KeywordSearchService(), "search"),
        )
        vector_result, keyword_result = await asyncio.gather(
            asyncio.to_thread(vector_search, payload.website_id, embedding, settings.vector_top_k),
            asyncio.to_thread(keyword_search, payload.website_id, payload.question, settings.keyword_top_k),
        )
        vector = vector_result
        keyword = keyword_result
        merge = cast(Callable[..., Any], getattr(HybridSearchService(), "merge"))
        candidates = merge(vector, keyword, settings.rrf_k, 20)
        reranked = await asyncio.to_thread(get_reranker_service().rerank, payload.question, candidates, settings.rerank_top_k)
        retrieval = RetrievalInfo(candidates_count=len(candidates), reranked_count=len(reranked), top_score=reranked[0].score if reranked else None)
        if not RelevanceService().is_relevant(reranked, settings.relevance_threshold):
            answer, sources = await LLMService().answer_general(payload.question), []
        else:
            context, sources = ContextBuilder().build(reranked)
            answer = await LLMService().answer_from_context(payload.question, context)
            if answer == NOT_FOUND:
                answer, sources = await LLMService().answer_general(payload.question), []
        await asyncio.to_thread(
            ChatHistoryRepository().save_exchange,
            website_id=payload.website_id,
            question=payload.question,
            answer=answer,
            sources=[source.model_dump(mode="json") for source in sources],
        )
        return ChatResponse(answer=answer, sources=sources, retrieval=retrieval)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception:
        logger.exception("Chat failed for website %s", payload.website_id)
        raise HTTPException(status_code=502, detail="Unable to answer that question right now.") from None
