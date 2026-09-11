from __future__ import annotations

from functools import lru_cache
from typing import Any, Protocol, cast

try:
    from sentence_transformers import SentenceTransformer as SentenceTransformerClass  # type: ignore[reportMissingImports]
except ImportError:  # pragma: no cover - handled at runtime / static analysis
    SentenceTransformerClass = None  # type: ignore[assignment]

from app.core.config import get_settings


class SentenceTransformerProtocol(Protocol):
    def get_sentence_embedding_dimension(self) -> int: ...

    def encode(
        self,
        texts: list[str],
        *,
        normalize_embeddings: bool,
        show_progress_bar: bool,
    ) -> Any: ...


class EmbeddingService:
    model: SentenceTransformerProtocol

    def __init__(self) -> None:
        settings = get_settings()
        if SentenceTransformerClass is None:
            raise RuntimeError("sentence-transformers package is required to initialize the embedding service.")

        self.model = cast(
            SentenceTransformerProtocol,
            SentenceTransformerClass(settings.embedding_model, device="cpu"),
        )
        actual = self.model.get_sentence_embedding_dimension()
        if actual != settings.embedding_dim:
            raise RuntimeError(f"Embedding model dimension {actual} does not match EMBEDDING_DIM {settings.embedding_dim}.")

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return cast(list[list[float]], embeddings.tolist())


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
