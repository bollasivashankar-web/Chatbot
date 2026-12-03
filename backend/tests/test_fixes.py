from fastapi.testclient import TestClient

from app.main import app
from app.repositories.page_repository import PageRepository
from app.services.content_cleaner import ContentCleaner
from app.services.content_extractor import ExtractedPage, Section
from app.services.relevance_service import is_not_found

client = TestClient(app, base_url="http://localhost")


def test_cleaner_keeps_decimals_and_versions_intact() -> None:
    page = ExtractedPage("Pricing", [Section("Plans", "The starter plan costs $19.99 per month. Version 2.1 adds exports for every team.")])
    cleaned = ContentCleaner().clean(page)
    assert cleaned is not None
    assert "$19.99" in cleaned.sections[0].content and "2.1" in cleaned.sections[0].content


def test_not_found_tolerates_model_drift() -> None:
    assert is_not_found("I couldn’t find that information on this website")
    assert is_not_found("  I couldn't find that information on this website.\n")
    assert not is_not_found("The office opens at 9.")


def test_invalid_website_ids_are_rejected_before_the_database() -> None:
    assert client.get("/api/websites/not-a-uuid").status_code == 422
    assert client.get("/api/websites/not-a-uuid/messages").status_code == 422
    assert client.delete("/api/websites/not-a-uuid").status_code == 422
    assert client.post("/api/chat", json={"website_id": "nope", "question": "Hello there"}).status_code == 422


class _Query:
    def __init__(self, store: dict[str, list[dict[str, str]]]) -> None:
        self.store, self.deleted = store, store.setdefault("deleted", [])

    def __getattr__(self, _name: str):
        return lambda *args, **kwargs: self._record(args)

    def _record(self, args: tuple) -> "_Query":
        if len(args) == 2 and args[0] == "id":
            self.deleted.extend(args[1])
        return self

    @property
    def data(self) -> list[dict[str, str]]:
        return self.store["rows"]


def test_delete_except_removes_only_pages_missing_from_the_crawl(monkeypatch) -> None:
    store = {"rows": [{"id": "1", "normalized_url": "https://a.com/"}, {"id": "2", "normalized_url": "https://a.com/gone"}]}

    class _Client:
        def table(self, _name: str) -> _Query:
            return _Query(store)

    monkeypatch.setattr("app.repositories.page_repository.get_supabase", lambda: _Client())
    assert PageRepository().delete_except("site", {"https://a.com/"}) == 1
    assert store["deleted"] == ["2"]


def test_crawler_decodes_utf8_pages_served_without_a_charset(monkeypatch) -> None:
    from app.core.config import Settings
    from app.services.crawler import WebsiteCrawler

    class _Response:
        is_redirect, url, encoding = False, "https://shop.example/", "ISO-8859-1"
        headers = {"content-type": "text/html"}

        def raise_for_status(self) -> None: ...
        def iter_content(self, _size: int):
            yield '<html><head><meta charset="utf-8"></head><body>Price £51.77</body></html>'.encode()
        def close(self) -> None: ...

    crawler = WebsiteCrawler(Settings())
    monkeypatch.setattr(crawler, "_assert_public", lambda _url: None)
    monkeypatch.setattr(crawler.session, "get", lambda *a, **k: _Response())
    page = crawler._fetch("https://shop.example/", "shop.example")
    assert page is not None and "£51.77" in page.html and "Â" not in page.html
