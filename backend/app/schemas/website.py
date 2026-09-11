from pydantic import BaseModel  # pyright: ignore[reportUnknownVariableType, reportMissingImports]


class WebsiteSummary(BaseModel):  # pyright: ignore[reportUntypedBaseClass]
    id: str
    base_url: str
    normalized_url: str
    domain: str
    status: str
    processing_step: str | None = None
    pages_count: int
    chunks_count: int
    error_message: str | None = None


class WebsiteDeleteResponse(BaseModel):  # pyright: ignore[reportUntypedBaseClass]
    id: str
    deleted: bool
