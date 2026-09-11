from app.utils.hashing import sha256_text


class Deduplicator:
    def page_hash(self, content: str) -> str:
        return sha256_text(content)

    def distinct_texts(self, texts: list[str]) -> list[str]:
        seen: set[str] = set()
        return [text for text in texts if not (key := sha256_text(text)) in seen and not seen.add(key)]
