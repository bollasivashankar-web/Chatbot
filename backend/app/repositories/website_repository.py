from typing import cast

from app.database.supabase_client import get_supabase


class WebsiteRepository:
    def create_or_get(self, *, base_url: str, normalized_url: str, domain: str) -> dict[str, object]:
        client = get_supabase()
        existing_rows = client.table("websites").select("*").eq("normalized_url", normalized_url).limit(1).execute().data or []
        existing = existing_rows[0] if existing_rows else None
        if existing:
            return cast(dict[str, object], client.table("websites").update({"status": "pending", "processing_step": "Queued", "error_message": None}).eq("id", existing["id"]).execute().data[0])
        return cast(dict[str, object], client.table("websites").insert({"base_url": base_url, "normalized_url": normalized_url, "domain": domain, "status": "pending", "processing_step": "Queued"}).execute().data[0])

    def get(self, website_id: str) -> dict[str, object] | None:
        rows = get_supabase().table("websites").select("*").eq("id", website_id).limit(1).execute().data or []
        return cast(dict[str, object] | None, rows[0] if rows else None)

    def list(self) -> list[dict[str, object]]:
        return cast(list[dict[str, object]], get_supabase().table("websites").select("*").order("created_at", desc=True).execute().data or [])

    def update(self, website_id: str, **values: object) -> dict[str, object]:
        return cast(dict[str, object], get_supabase().table("websites").update(values).eq("id", website_id).execute().data[0])

    def delete(self, website_id: str) -> bool:
        response = get_supabase().table("websites").delete().eq("id", website_id).execute()
        return bool(response.data)
