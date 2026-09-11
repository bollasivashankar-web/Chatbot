from app.services.content_extractor import ExtractedPage, Section
from app.utils.text_utils import normalize_whitespace


class ContentCleaner:
    def clean(self, page: ExtractedPage) -> ExtractedPage | None:
        seen: set[str] = set()
        cleaned: list[Section] = []
        for section in page.sections:
            sentences = [normalize_whitespace(value) for value in section.content.split(".")]
            unique = [sentence for sentence in sentences if len(sentence) >= 3 and sentence.lower() not in seen and not seen.add(sentence.lower())]
            content = ". ".join(unique).strip()
            if len(content) >= 50:
                cleaned.append(Section(section.heading, content))
        return ExtractedPage(page.title, cleaned) if cleaned else None
