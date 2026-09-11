from typing import Any

from app.repositories.chunk_repository import ChunkRepository

_STOP_WORDS = {"about", "does", "from", "have", "into", "that", "the", "their", "there", "these", "they", "this", "what", "when", "where", "which", "with", "would"}


class KeywordSearchService:
    def search(self, website_id: str, query: str, count: int) -> list[dict[str, Any]]:
        repository = ChunkRepository()
        results = repository.keyword_search(website_id, query, count)
        if len(results) >= count:
            return results

        seen = {str(item["chunk_id"]) for item in results}
        for term in query.lower().replace("'", " ").split():
            term = "".join(character for character in term if character.isalnum())
            if len(term) < 3 or term in _STOP_WORDS:
                continue
            for item in repository.keyword_search(website_id, term, count):
                chunk_id = str(item["chunk_id"])
                if chunk_id not in seen:
                    results.append(item)
                    seen.add(chunk_id)
                    if len(results) == count:
                        return results
        return results
