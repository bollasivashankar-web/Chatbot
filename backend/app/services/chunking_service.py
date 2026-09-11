from dataclasses import dataclass
import re

from app.services.content_extractor import ExtractedPage
from app.utils.text_utils import count_tokens_approximately


@dataclass(frozen=True)
class ChunkDraft:
    heading: str | None
    content: str
    token_count: int


class ChunkingService:
    def __init__(self, chunk_size: int, overlap: int) -> None:
        self.chunk_size, self.overlap = chunk_size, min(overlap, chunk_size // 2)

    def chunk(self, page: ExtractedPage) -> list[ChunkDraft]:
        result: list[ChunkDraft] = []
        for section in page.sections:
            sentences = [item.strip() for item in re.split(r"(?<=[.!?])\s+", section.content) if item.strip()]
            current: list[str] = []
            words = 0
            for sentence in sentences:
                parts = [" ".join(sentence.split()[index:index + self.chunk_size]) for index in range(0, len(sentence.split()), self.chunk_size)]
                for part in parts:
                    part_words = count_tokens_approximately(part)
                    if current and words + part_words > self.chunk_size:
                        body = " ".join(current)
                        result.append(ChunkDraft(section.heading, body, count_tokens_approximately(body)))
                        carry: list[str] = []
                        carry_words = 0
                        for item in reversed(current):
                            item_words = count_tokens_approximately(item)
                            if carry_words + item_words > self.overlap:
                                break
                            carry.insert(0, item); carry_words += item_words
                        current, words = carry, carry_words
                    current.append(part); words += part_words
            if current:
                body = " ".join(current)
                result.append(ChunkDraft(section.heading, body, count_tokens_approximately(body)))
        return result
