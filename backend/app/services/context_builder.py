from app.schemas.common import Source
from app.services.reranker_service import RerankedCandidate


class ContextBuilder:
    def build(self, candidates: list[RerankedCandidate], max_characters: int = 8_000) -> tuple[str, list[Source]]:
        blocks: list[str] = []
        sources: list[Source] = []
        seen: set[str] = set()
        used = 0
        for item in candidates:
            candidate = item.candidate
            if candidate.chunk_id in seen:
                continue
            source = Source(title=candidate.page_title, heading=candidate.heading, url=candidate.page_url)
            block = f"SOURCE\nTitle: {source.title or 'Untitled'}\nHeading: {source.heading or 'General'}\nURL: {source.url}\nContent:\n{candidate.content}"
            if used + len(block) > max_characters:
                break
            blocks.append(block); sources.append(source); seen.add(candidate.chunk_id); used += len(block)
        return "\n\n---\n\n".join(blocks), sources
