from app.services.content_cleaner import ContentCleaner
from app.services.content_extractor import ExtractedPage, Section
from app.services.deduplicator import Deduplicator


def test_cleaner_removes_repeated_content_and_hashes_deterministically() -> None:
    page = ExtractedPage("Test", [Section("Heading", "Useful sentence with sufficient detail. Useful sentence with sufficient detail. Another useful sentence that gives more detail.")])
    cleaned = ContentCleaner().clean(page)
    assert cleaned is not None
    assert cleaned.sections[0].content.count("Useful sentence") == 1
    assert Deduplicator().page_hash("content") == Deduplicator().page_hash("content")
