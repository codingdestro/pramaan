from datetime import UTC, datetime
from pathlib import Path

from pramaan.data.providers.filings import FilingSnapshotProvider

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
FIXTURE = Path(__file__).parents[1] / "data" / "snapshots" / "demo" / "filings.jsonl"


def test_fetch_filters_by_symbol_and_as_of():
    result = FilingSnapshotProvider(FIXTURE).fetch("DEMO.NS", NOW)

    assert result.error is None
    assert len(result.documents) == 2
    assert all("DEMO.NS" in document.symbols for document in result.documents)
    assert all(document.published_at <= NOW for document in result.documents)


def test_fetch_excludes_a_future_filing():
    documents = FilingSnapshotProvider(FIXTURE).fetch("DEMO.NS", NOW).documents

    assert all("future" not in (document.url or "") for document in documents)


def test_document_ids_are_deterministic():
    first = FilingSnapshotProvider(FIXTURE).fetch("DEMO.NS", NOW).documents
    second = FilingSnapshotProvider(FIXTURE).fetch("DEMO.NS", NOW).documents

    assert [document.id for document in first] == [document.id for document in second]
    assert all(document.content_hash for document in first)


def test_health_reports_the_record_count():
    health = FilingSnapshotProvider(FIXTURE).health()

    assert health.ok is True
    assert health.name == "filings"
    assert "4" in health.detail


def test_missing_file_reports_failure(tmp_path):
    provider = FilingSnapshotProvider(tmp_path / "missing.jsonl")

    health = provider.health()
    result = provider.fetch("DEMO.NS", NOW)

    assert health.ok is False
    assert result.error is not None
    assert result.documents == ()
