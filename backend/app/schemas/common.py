from pydantic import BaseModel  # pyright: ignore[reportMissingImports, reportUnknownVariableType]


class Source(BaseModel):  # pyright: ignore[reportUntypedBaseClass]
    title: str | None = None
    heading: str | None = None
    url: str


class RetrievalInfo(BaseModel):  # pyright: ignore[reportUntypedBaseClass]
    candidates_count: int
    reranked_count: int
    top_score: float | None = None
