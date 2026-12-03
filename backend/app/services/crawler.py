import ipaddress
import logging
import socket
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, cast
from urllib.parse import urljoin, urlparse

import requests  # type: ignore[reportMissingImports, reportMissingModuleSource]
from bs4 import BeautifulSoup, UnicodeDammit  # type: ignore[reportMissingImports]

from app.core.config import Settings
from app.services.robots_service import RobotsService
from app.services.render_service import RenderService
from app.services.sitemap_service import SitemapService
from app.utils.url_utils import is_internal_html_url, normalize_url

logger = logging.getLogger(__name__)
USER_AGENT = "WebsiteAIChatbot/1.0"


@dataclass(frozen=True)
class CrawledPage:
    url: str
    html: str


class WebsiteCrawler:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"})

    @staticmethod
    def _assert_public(url: str) -> None:
        host = urlparse(url).hostname
        if not host:
            raise ValueError("Website hostname is missing.")
        try:
            addresses = {value[4][0] for value in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
        except socket.gaierror as exc:
            raise ValueError("Website hostname cannot be resolved.") from exc
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("Private or reserved network addresses cannot be crawled.")

    def _fetch(self, url: str, domain: str, redirects: int = 0) -> CrawledPage | None:
        self._assert_public(url)
        for attempt in range(3):
            response = None
            try:
                response = self.session.get(url, timeout=self.settings.request_timeout, allow_redirects=False, stream=True)
                if response.is_redirect:
                    location = response.headers.get("location")
                    target = self._normalise_internal_url(urljoin(url, location), domain) if location else None
                    return self._fetch(target, domain, redirects + 1) if redirects < 5 and target else None
                response.raise_for_status()
                if "text/html" not in response.headers.get("content-type", "").lower():
                    return None
                # Read in blocks so a missing or false Content-Length cannot pull an unbounded body into memory.
                content = bytearray()
                for block in response.iter_content(65_536):
                    content += block
                    if len(content) > self.settings.max_page_bytes:
                        return None
                # requests assumes ISO-8859-1 when the header has no charset, which garbles UTF-8 pages ("Â£"); let bs4 honour <meta charset> or sniff.
                declared = [response.encoding] if "charset=" in response.headers.get("content-type", "").lower() and response.encoding else []
                html = UnicodeDammit(bytes(content), declared, is_html=True).unicode_markup or content.decode("utf-8", errors="replace")
                return CrawledPage(normalize_url(response.url), html)
            except requests.RequestException as exc:
                if attempt == 2:
                    logger.info("Skipping %s after retries: %s", url, exc)
                    return None
                time.sleep(0.5 * (attempt + 1))
            finally:
                if response is not None:
                    response.close()
        return None

    @staticmethod
    def _normalise_internal_url(url: str, domain: str) -> str | None:
        try:
            normalized = normalize_url(url)
        except ValueError:
            return None
        host = urlparse(normalized).netloc.lower()
        canonical_host = domain.lower().removeprefix("www.")
        return normalized if host.removeprefix("www.") == canonical_host and is_internal_html_url(normalized, host) else None

    def _internal_links(self, html: str, page_url: str, domain: str) -> set[str]:
        soup = cast(Any, BeautifulSoup(html, "lxml"))
        return {
            child
            for link in cast(list[Any], soup.find_all("a", href=True))
            if (child := self._normalise_internal_url(urljoin(page_url, cast(str, link.get("href"))), domain))
        }

    def crawl(self, start_url: str) -> list[CrawledPage]:
        root = normalize_url(start_url)
        self._assert_public(root)
        domain = urlparse(root).netloc
        robots = RobotsService(USER_AGENT, self.settings.request_timeout).load(root)
        candidates = {
            normalized
            for url in SitemapService().discover(root, self.settings.request_timeout, USER_AGENT)
            if (normalized := self._normalise_internal_url(url, domain))
        }
        start_section = urlparse(root).path.strip("/").split("/", 1)[0].lower()
        queue: deque[tuple[str, int]] = deque(
            [(root, 0), *((url, 1) for url in sorted(candidates, key=lambda value: (not urlparse(value).path.lower().startswith(f"/{start_section}"), value)))]
        )
        visited: set[str] = set()
        pages: list[CrawledPage] = []
        while queue and len(pages) < self.settings.max_pages:
            url, depth = queue.popleft()
            if url in visited or not RobotsService.allowed(robots, url, USER_AGENT):
                continue
            visited.add(url)
            page = self._fetch(url, domain)
            if not page:
                continue
            links = self._internal_links(page.html, page.url, domain)
            if not links:
                rendered_html = RenderService().render(page.url, self.settings.request_timeout)
                if rendered_html:
                    page = CrawledPage(page.url, rendered_html)
                    links = self._internal_links(rendered_html, page.url, domain)
            if depth < self.settings.max_depth:
                queue.extend((child, depth + 1) for child in sorted(links) if child not in visited)
            pages.append(page)
            time.sleep(self.settings.crawl_delay_seconds)
        return pages
