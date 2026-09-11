from app.utils.url_utils import is_internal_html_url, normalize_url
from app.services.crawler import WebsiteCrawler


def test_normalizes_tracking_and_fragments() -> None:
    assert normalize_url("HTTPS://Example.com/about/?utm_source=x&tab=team#people") == "https://example.com/about?tab=team"


def test_internal_link_filtering() -> None:
    assert is_internal_html_url("https://example.com/about", "example.com")
    assert not is_internal_html_url("https://other.com/about", "example.com")
    assert not is_internal_html_url("https://example.com/file.pdf", "example.com")


def test_crawler_skips_non_http_links() -> None:
    assert WebsiteCrawler._normalise_internal_url("mailto:hello@example.com", "example.com") is None
    assert WebsiteCrawler._normalise_internal_url("javascript:void(0)", "example.com") is None
    assert WebsiteCrawler._normalise_internal_url("https://example.com/about", "example.com") == "https://example.com/about"
    assert WebsiteCrawler._normalise_internal_url("https://example.com/about", "www.example.com") == "https://example.com/about"


def test_crawler_collects_internal_links() -> None:
    crawler = WebsiteCrawler.__new__(WebsiteCrawler)
    html = '<a href="/tickets">Tickets</a><a href="https://other.com">Other</a>'

    assert crawler._internal_links(html, "https://example.com", "example.com") == {"https://example.com/tickets"}
