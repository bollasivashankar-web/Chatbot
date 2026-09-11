from typing import Any

from app.database.supabase_client import get_supabase


class PageRepository:
    def get_by_url(self, website_id: str, normalized_url: str) -> dict[str, Any] | None:
        rows = (
            get_supabase()
            .table("pages")
            .select("*")
            .eq("website_id", website_id)
            .eq("normalized_url", normalized_url)
            .limit(1)
            .execute()
            .data
            or []
        )
        return rows[0] if rows else None

    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        return get_supabase().table("pages").upsert(payload, on_conflict="website_id,normalized_url").execute().data[0]

    def count_by_website(self, website_id: str) -> int:
        response = get_supabase().table("pages").select("id", count="exact").eq("website_id", website_id).execute()
        return response.count or 0
