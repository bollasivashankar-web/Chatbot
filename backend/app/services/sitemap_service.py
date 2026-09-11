from urllib.parse import urljoin
import xml.etree.ElementTree as ET

import requests  # type: ignore[import-not-found]


class SitemapService:
    def discover(self, base_url: str, timeout: int, user_agent: str) -> set[str]:
        try:
            response = requests.get(urljoin(base_url, "/sitemap.xml"), headers={"User-Agent": user_agent}, timeout=timeout)
            if not response.ok or len(response.content) > 5_000_000:
                return set()

            root = ET.fromstring(response.content)
            urls: set[str] = set()

            for node in root.iter():
                if node.tag.endswith("loc"):
                    loc = (node.text or "").strip()
                    if loc.startswith(("http://", "https://")):
                        urls.add(loc)

            return urls
        except (requests.RequestException, ET.ParseError):
            return set()
