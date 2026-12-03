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

    def delete_except(self, website_id: str, keep_urls: set[str]) -> int:
        """Delete pages of a website whose URL is not in keep_urls; chunks cascade."""
        client = get_supabase()
        rows = client.table("pages").select("id, normalized_url").eq("website_id", website_id).execute().data or []
        stale = [row["id"] for row in rows if row["normalized_url"] not in keep_urls]
        for start in range(0, len(stale), 100):  # keeps the id list well under PostgREST's URL length limit
            client.table("pages").delete().in_("id", stale[start:start + 100]).execute()
        return len(stale)
