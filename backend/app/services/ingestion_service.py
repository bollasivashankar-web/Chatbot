import logging
import time
from datetime import datetime, timezone

from app.core.config import get_settings
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.page_repository import PageRepository
from app.repositories.website_repository import WebsiteRepository
from app.services.chunking_service import ChunkingService
from app.services.content_cleaner import ContentCleaner
from app.services.content_extractor import ContentExtractor
from app.services.crawler import WebsiteCrawler
from app.services.deduplicator import Deduplicator
from app.services.embedding_service import get_embedding_service
from app.services.render_service import RenderService

logger = logging.getLogger(__name__)


class IngestionService:
    @staticmethod
    def _record_totals(pages: PageRepository, chunks: ChunkRepository, website_id: str) -> tuple[int, int]:
        for attempt in range(3):
            try:
                return pages.count_by_website(website_id), chunks.count_by_website(website_id)
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(attempt + 1)
        raise RuntimeError("Unable to read indexed-content totals.")

    def ingest(self, website_id: str) -> None:
        settings = get_settings()
        websites, pages, chunks = WebsiteRepository(), PageRepository(), ChunkRepository()
        website = websites.get(website_id)
        if not website:
            return
        normalized_url = website.get("normalized_url")
        if not isinstance(normalized_url, str):
            raise ValueError(f"Website {website_id} is missing a valid normalized_url.")
        try:
            websites.update(website_id, status="crawling", processing_step="Crawling website")
            crawled = WebsiteCrawler(settings).crawl(normalized_url)
            websites.update(website_id, status="processing", processing_step="Extracting and indexing content")
            indexed_urls: set[str] = set()
            extractor, cleaner, deduplicator = ContentExtractor(), ContentCleaner(), Deduplicator()
            chunker = ChunkingService(settings.chunk_size, settings.chunk_overlap)
            embeddings = get_embedding_service()
            for crawled_page in crawled:
                extracted = extractor.extract(crawled_page.html)
                if not extracted:
                    rendered_html = RenderService().render(crawled_page.url, settings.request_timeout)
                    extracted = extractor.extract(rendered_html) if rendered_html else None
                cleaned = cleaner.clean(extracted) if extracted else None
                if not cleaned:
                    continue
                content = "\n".join(section.content for section in cleaned.sections)
                content_hash = deduplicator.page_hash(content)
                existing = pages.get_by_url(website_id, crawled_page.url)
                indexed_urls.add(crawled_page.url)
                if existing and existing.get("content_hash") == content_hash:
                    continue
                page = pages.save({"website_id": website_id, "url": crawled_page.url, "normalized_url": crawled_page.url, "title": cleaned.title, "content": content, "content_hash": content_hash, "crawl_status": "completed", "last_crawled_at": datetime.now(timezone.utc).isoformat()})
                drafts = chunker.chunk(cleaned)
                vectors = embeddings.embed_documents([draft.content for draft in drafts]) if drafts else []
                rows: list[dict[str, object]] = []
                for index, draft in enumerate(drafts):
                    vector = vectors[index] if index < len(vectors) else None
                    rows.append({
                        "website_id": website_id,
                        "page_id": page["id"],
                        "chunk_index": index,
                        "heading": draft.heading,
                        "content": draft.content,
                        "token_count": draft.token_count,
                        "embedding": vector,
                    })
                chunks.replace_for_page(page["id"], rows)
            # Only prune after a crawl that indexed something, so an outage never wipes a working index.
            if indexed_urls:
                pages.delete_except(website_id, indexed_urls)
            total_pages, total_chunks = self._record_totals(pages, chunks, website_id)
            if not total_chunks:
                raise ValueError("No meaningful website content was available for indexing.")
            websites.update(website_id, status="completed", processing_step="Completed", pages_count=total_pages, chunks_count=total_chunks)
        except Exception as exc:
            logger.exception("Ingestion failed for website %s", website_id)
            websites.update(website_id, status="failed", processing_step="Failed", error_message=str(exc)[:500])
