from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256

from pramaan.data.ingest import IngestService
from pramaan.data.providers.base import ProviderHealth, ProviderResult
from pramaan.db.repo import (
    connect,
    count_documents,
    init_db,
    list_quotes,
    search_passages,
)
from pramaan.domain.ids import document_id
from pramaan.domain.models import Document, Quote

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "DEMO.NS"


class FakeProvider:
    def __init__(self, name, result):
        self.name = name
        self._result = result

    def health(self):
        return ProviderHealth(name=self.name, ok=True, latency_ms=1, checked_at=NOW)

    def fetch(self, symbol, as_of):
        return self._result


def a_document(text="Demo revenue grew 12 percent", source="snap"):
    digest = sha256(text.encode("utf-8")).hexdigest()
    return Document(
        id=document_id(source, None, digest),
        tier="exchange_filing",
        source=source,
        url=None,
        title="Demo filing",
        symbols=(SYMBOL,),
        published_at=NOW,
        fetched_at=NOW,
        content_hash=digest,
        mime="text/plain",
        text=text,
    )


def a_quote():
    return Quote(
        symbol=SYMBOL,
        price=Decimal("100.50"),
        change_pct=1.2,
        as_of=NOW,
        source="nse",
    )


def service_with(conn, providers):
    return IngestService(conn, providers)


def test_ingest_persists_documents_and_quotes(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    provider = FakeProvider("one", ProviderResult(documents=(a_document(),), quotes=(a_quote(),)))

    summary = service_with(conn, [provider]).ingest(SYMBOL, NOW)

    assert summary.documents == 1
    assert summary.quotes == 1
    assert summary.sources == ("one",)
    assert count_documents(conn) == 1
    assert list_quotes(conn, SYMBOL) == [a_quote()]


def test_ingest_indexes_passages(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    document = a_document("Demo revenue grew 12 percent")
    provider = FakeProvider("one", ProviderResult(documents=(document,)))

    service_with(conn, [provider]).ingest(SYMBOL, NOW)

    hits = search_passages(conn, "revenue")
    assert hits
    assert hits[0].doc_id == document.id


def test_ingest_dedupes_documents_across_providers(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    document = a_document()
    providers = [
        FakeProvider("one", ProviderResult(documents=(document,))),
        FakeProvider("two", ProviderResult(documents=(document,))),
    ]

    summary = service_with(conn, providers).ingest(SYMBOL, NOW)

    assert summary.documents == 1
    assert count_documents(conn) == 1


def test_ingest_collects_errors_without_aborting(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    providers = [
        FakeProvider("bad", ProviderResult(error="down")),
        FakeProvider("good", ProviderResult(documents=(a_document(),))),
    ]

    summary = service_with(conn, providers).ingest(SYMBOL, NOW)

    assert summary.documents == 1
    assert summary.errors == ("bad: down",)


def test_ingest_marks_stale_data(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    provider = FakeProvider("one", ProviderResult(stale=True))

    summary = service_with(conn, [provider]).ingest(SYMBOL, NOW)

    assert summary.stale is True


def test_ingest_survives_a_provider_exception(tmp_path):
    class Broken:
        name = "broken"

        def health(self):
            raise RuntimeError("unused")

        def fetch(self, symbol, as_of):
            raise RuntimeError("boom")

    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)

    summary = service_with(conn, [Broken()]).ingest(SYMBOL, NOW)

    assert summary.documents == 0
    assert summary.errors == ("broken: boom",)
