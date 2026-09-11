from app.services.chunking_service import ChunkingService
from app.services.content_extractor import ExtractedPage, Section


def test_heading_aware_chunking_preserves_metadata_and_size() -> None:
    page = ExtractedPage("Pricing", [Section("Pricing › Plans", " ".join(f"word{i}" for i in range(30)) + ".")])
    chunks = ChunkingService(chunk_size=10, overlap=2).chunk(page)
    assert [chunk.token_count for chunk in chunks] == [10, 10, 10]
    assert all(chunk.heading == "Pricing › Plans" for chunk in chunks)
