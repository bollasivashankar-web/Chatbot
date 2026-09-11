import asyncio

import pytest
from fastapi import BackgroundTasks, HTTPException

from app.api.routes import ingest
from app.schemas.ingest import IngestRequest


class FakeWebsiteRepository:
    def create_or_get(self, **_: str) -> dict[str, str]:
        return {"id": "website-id", "status": "pending"}


def test_ingest_queues_a_valid_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest, "WebsiteRepository", FakeWebsiteRepository)

    result = asyncio.run(
        ingest.ingest_website(
            IngestRequest(url="https://example.com"),
            BackgroundTasks(),
        )
    )

    assert result.website_id == "website-id"
    assert result.status == "pending"


class FailingWebsiteRepository:
    def create_or_get(self, **_: str) -> dict[str, str]:
        raise Exception("database connection failed")


def test_ingest_returns_actionable_error_when_storage_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ingest, "WebsiteRepository", FailingWebsiteRepository)

    with pytest.raises(HTTPException) as exception:
        asyncio.run(
            ingest.ingest_website(
                IngestRequest(url="https://example.com"),
                BackgroundTasks(),
            )
        )

    assert exception.value.status_code == 503
    assert "Supabase database is unavailable" in exception.value.detail
