# pyright: reportMissingImports=false, reportUnknownVariableType=false, reportUntypedBaseClass=false
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import RetrievalInfo, Source


class ChatRequest(BaseModel):
    website_id: UUID
    question: str = Field(min_length=3, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    retrieval: RetrievalInfo


class ChatMessage(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    sources: list[Source] = []
    created_at: datetime
