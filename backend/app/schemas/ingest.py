# pyright: reportMissingImports=false, reportUnknownVariableType=false, reportUntypedBaseClass=false
from pydantic import AnyHttpUrl, BaseModel


class IngestRequest(BaseModel):
    url: AnyHttpUrl


class IngestResponse(BaseModel):
    website_id: str
    normalized_url: str
    status: str
    processing_step: str | None = None
