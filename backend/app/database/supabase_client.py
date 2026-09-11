from functools import lru_cache
from importlib import import_module
from typing import Any, Callable, cast

from app.core.config import get_settings


_create_client = cast(
    Callable[[str, str], Any],
    getattr(import_module("supabase"), "create_client"),
)


@lru_cache
def get_supabase() -> Any:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be configured.")
    return _create_client(settings.supabase_url, settings.supabase_key)

