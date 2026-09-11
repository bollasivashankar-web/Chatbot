from typing import Any

from app.repositories.chunk_repository import ChunkRepository


class VectorSearchService:
    def search(self, website_id: str, embedding: list[float], count: int) -> list[dict[str, Any]]:
        return ChunkRepository().vector_search(website_id, embedding, count)
