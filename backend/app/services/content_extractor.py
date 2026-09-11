# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from dataclasses import dataclass
from typing import Any

from bs4 import BeautifulSoup  # type: ignore[reportMissingImports]

from app.utils.text_utils import normalize_whitespace


@dataclass(frozen=True)
class Section:
    heading: str | None
    content: str


@dataclass(frozen=True)
class ExtractedPage:
    title: str
    sections: list[Section]


class ContentExtractor:
    removable = ("script", "style", "noscript", "svg", "iframe", "nav", "footer", "form")

    def extract(self, html: str) -> ExtractedPage | None:
        soup: Any = BeautifulSoup(html, "lxml")
        for tag in soup(self.removable):
            tag.decompose()
        for selector in ("[id*='cookie' i]", "[class*='cookie' i]", "[id*='banner' i]"):
            for tag in soup.select(selector):
                tag.decompose()
        title = normalize_whitespace(soup.title.get_text(" ", strip=True)) if soup.title else "Untitled page"
        root = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"}) or soup.body
        if not root:
            return None
        heading_path: list[str] = []
        sections: list[Section] = []
        buffer: list[str] = []
        active_heading: str | None = None
        for node in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "td"], recursive=True):
            text = normalize_whitespace(node.get_text(" ", strip=True))
            if not text:
                continue
            if node.name and node.name.startswith("h"):
                if buffer:
                    sections.append(Section(active_heading, " ".join(buffer)))
                    buffer = []
                level = int(node.name[1])
                heading_path = heading_path[:level - 1] + [text]
                active_heading = " › ".join(heading_path)
            else:
                buffer.append(text)
        if buffer:
            sections.append(Section(active_heading, " ".join(buffer)))
        return ExtractedPage(title=title[:300], sections=sections) if sum(len(section.content) for section in sections) >= 100 else None
