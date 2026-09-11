# pyright: reportMissingImports=false, reportUnknownVariableType=false, reportUntypedBaseClass=false

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from the backend environment file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str = ""
    supabase_key: str = ""
    embedding_model: str = "sentence-transformers/multi-qa-MiniLM-L6-dot-v1"
    embedding_dim: int = Field(default=384, gt=0)
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    max_pages: int = Field(default=500, ge=1, le=1000)
    max_depth: int = Field(default=3, ge=0, le=8)
    request_timeout: int = Field(default=15, ge=1, le=60)
    max_page_bytes: int = Field(default=2_000_000, ge=100_000, le=20_000_000)
    crawl_delay_seconds: float = Field(default=0.3, ge=0, le=5)
    chunk_size: int = Field(default=800, ge=100, le=2000)
    chunk_overlap: int = Field(default=100, ge=0, le=500)
    vector_top_k: int = Field(default=20, ge=1, le=50)
    keyword_top_k: int = Field(default=20, ge=1, le=50)
    rerank_top_k: int = Field(default=10, ge=1, le=10)
    relevance_threshold: float = 0.0
    rrf_k: int = Field(default=60, ge=1, le=200)
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4.1-mini"
    llm_provider: str = "openai"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-latest"
    llm_timeout_seconds: float = Field(default=45, ge=5, le=120)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allowed_hosts: str = "localhost,127.0.0.1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
