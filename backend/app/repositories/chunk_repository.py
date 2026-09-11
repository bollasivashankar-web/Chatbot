from typing import Any, cast

from app.database.supabase_client import get_supabase


class ChunkRepository:
    def replace_for_page(self, page_id: str, rows: list[dict[str, Any]]) -> None:
        client = get_supabase()
        client.table("chunks").delete().eq("page_id", page_id).execute()
        if rows:
            client.table("chunks").insert(rows).execute()

    def vector_search(self, website_id: str, embedding: list[float], count: int) -> list[dict[str, Any]]:
        data = get_supabase().rpc("match_chunks_vector", {"query_embedding": embedding, "filter_website_id": website_id, "match_count": count}).execute().data
        return cast(list[dict[str, Any]], data or [])

    def keyword_search(self, website_id: str, query: str, count: int) -> list[dict[str, Any]]:
        data = get_supabase().rpc("match_chunks_keyword", {"query_text": query, "filter_website_id": website_id, "match_count": count}).execute().data
        return cast(list[dict[str, Any]], data or [])

    def count_by_website(self, website_id: str) -> int:
        response = get_supabase().table("chunks").select("id", count="exact").eq("website_id", website_id).execute()
        return response.count or 0
