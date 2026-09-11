import asyncio

import pytest
from fastapi import HTTPException

from app.api.routes import chat as chat_route
from app.schemas.chat import ChatRequest


def test_chat_rejects_a_deleted_website(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chat_route.WebsiteRepository, "get", lambda _self, _website_id: None)

    with pytest.raises(HTTPException, match="Website not found") as error:
        asyncio.run(chat_route.chat(ChatRequest(website_id="00000000-0000-0000-0000-000000000000", question="Hello")))

    assert error.value.status_code == 404
