from app.utils.hashing import sha256_text


class Deduplicator:
    def page_hash(self, content: str) -> str:
        return sha256_text(content)

