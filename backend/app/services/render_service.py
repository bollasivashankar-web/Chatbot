import importlib
import logging
from typing import Any

logger = logging.getLogger(__name__)


class RenderService:
    """Expensive fallback used only after static HTML fails extraction."""
    def render(self, url: str, timeout_seconds: int) -> str | None:
        try:
            sync_playwright = importlib.import_module("playwright.sync_api").sync_playwright
            with sync_playwright() as playwright:
                browser: Any = playwright.chromium.launch(headless=True)
                page: Any = browser.new_page()
                page.goto(url, wait_until="networkidle", timeout=timeout_seconds * 1000)
                html: Any = page.content()
                browser.close()
                return str(html)
        except Exception as exc:
            logger.info("JavaScript rendering fallback unavailable for %s: %s", url, exc)
            return None
