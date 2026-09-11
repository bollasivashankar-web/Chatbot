from typing import Any, cast

from app.database.supabase_client import get_supabase


class ChatHistoryRepository:
    def list_for_website(self, website_id: str) -> list[dict[str, object]]:
        data = (
            get_supabase()
            .table("chat_messages")
            .select("id, role, content, sources, created_at")
            .eq("website_id", website_id)
            .order("created_at")
            .order("id")
            .execute()
            .data
            or []
        )
        return cast(list[dict[str, object]], data)

    def save_exchange(
        self,
        *,
        website_id: str,
        question: str,
        answer: str,
        sources: list[dict[str, object]],
    ) -> None:
        get_supabase().table("chat_messages").insert(
            [
                {
                    "website_id": website_id,
                    "role": "user",
                    "content": question,
                    "sources": [],
                },
                {
                    "website_id": website_id,
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                },
            ]
        ).execute()
