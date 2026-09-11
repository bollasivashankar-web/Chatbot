from app.services.ingestion_service import IngestionService


class _Counter:
    def __init__(self, value: int, failures: int = 0) -> None:
        self.value = value
        self.failures = failures

    def count_by_website(self, _website_id: str) -> int:
        if self.failures:
            self.failures -= 1
            raise ConnectionError("temporary network error")
        return self.value


def test_index_totals_retry_after_temporary_failure(monkeypatch) -> None:
    monkeypatch.setattr("app.services.ingestion_service.time.sleep", lambda _: None)

    assert IngestionService._record_totals(_Counter(3, failures=1), _Counter(9), "website-id") == (3, 9)
