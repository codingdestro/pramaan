import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256

import pytest

from pramaan.db.repo import (
    append_event,
    connect,
    count_documents,
    create_run,
    get_claim,
    get_document,
    get_document_by_hash,
    init_db,
    list_claims,
    list_events,
    list_quotes,
    search_passages,
    update_claim_verification,
    upsert_claim,
    upsert_document,
    upsert_passage,
    upsert_quote,
)
from pramaan.domain.ids import claim_id, document_id, new_run_id, passage_id
from pramaan.domain.models import (
    Claim,
    Document,
    Passage,
    Quote,
    RunContext,
    TraceEvent,
    Verification,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "RELIANCE.NS"


@pytest.fixture()
def conn(tmp_path):
    connection = connect(tmp_path / "pramaan.db")
    init_db(connection)
    return connection


def a_document(text="Q2 revenue grew 12 percent", source="nse") -> Document:
    content_hash = sha256(text.encode("utf-8")).hexdigest()
    return Document(
        id=document_id(source, None, content_hash),
        tier="exchange_filing",
        source=source,
        url=None,
        title="Q2 results",
        symbols=(SYMBOL,),
        published_at=NOW,
        fetched_at=NOW,
        content_hash=content_hash,
        mime="text/plain",
        text=text,
    )


def a_passage(doc: Document, start: int = 0, end: int | None = None) -> Passage:
    stop = len(doc.text) if end is None else end
    return Passage(
        id=passage_id(doc.id, start, stop),
        doc_id=doc.id,
        char_start=start,
        char_end=stop,
        text=doc.text[start:stop],
    )


def a_claim(run_id: str, doc: Document, passage: Passage) -> Claim:
    return Claim(
        id=claim_id(run_id, doc.id, 0, "revenue"),
        subject=SYMBOL,
        predicate="revenue",
        value=Decimal("12"),
        unit="percent",
        as_of=date(2026, 12, 9),
        tier="exchange_filing",
        passages=(passage,),
        status="supported",
        verification=Verification(method="span", score=1.0, checked_at=NOW),
    )


def test_init_is_idempotent(conn):
    init_db(conn)


def test_document_roundtrip_and_idempotent_upsert(conn):
    doc = a_document()
    upsert_document(conn, doc)
    upsert_document(conn, doc)
    assert count_documents(conn) == 1
    assert get_document(conn, doc.id) == doc


def test_duplicate_content_is_found_by_hash(conn):
    first = a_document()
    second = a_document(source="other")
    upsert_document(conn, first)
    upsert_document(conn, second)

    assert count_documents(conn) == 1
    assert get_document_by_hash(conn, first.content_hash) == first


def test_passage_search_uses_fts(conn):
    revenue_doc = a_document("Q2 revenue grew 12 percent")
    fraud_doc = a_document("Auditor found fraud in the accounts", source="news")
    for doc in (revenue_doc, fraud_doc):
        upsert_document(conn, doc)
        upsert_passage(conn, a_passage(doc))

    assert [hit.doc_id for hit in search_passages(conn, "revenue")] == [revenue_doc.id]
    assert [hit.doc_id for hit in search_passages(conn, "fraud")] == [fraud_doc.id]
    assert search_passages(conn, "unrelated") == []


def test_claim_roundtrip_with_passages(conn):
    doc = a_document()
    upsert_document(conn, doc)
    passage = a_passage(doc)
    upsert_passage(conn, passage)
    run = RunContext(id=new_run_id(), symbol=SYMBOL, as_of=NOW, mode="live")
    create_run(conn, run)

    claim = a_claim(run.id, doc, passage)
    upsert_claim(conn, claim, run.id)

    assert get_claim(conn, claim.id) == claim


def test_events_are_append_only_and_ordered(conn):
    run = RunContext(id=new_run_id(), symbol=SYMBOL, as_of=NOW, mode="live")
    create_run(conn, run)
    first = TraceEvent(seq=0, stage="intake", payload={"n": 1}, at=NOW, duration_ms=1, cost_usd=0.0)
    second = TraceEvent(seq=1, stage="admission", payload={}, at=NOW, duration_ms=2, cost_usd=0.01)

    append_event(conn, run.id, first)
    append_event(conn, run.id, second)

    assert [event.stage for event in list_events(conn, run.id)] == ["intake", "admission"]
    with pytest.raises(sqlite3.IntegrityError):
        append_event(conn, run.id, first)


def test_claim_requires_an_existing_run(conn):
    doc = a_document()
    upsert_document(conn, doc)
    passage = a_passage(doc)
    upsert_passage(conn, passage)
    orphan_run = "run_ffffffffffffffff"
    claim = a_claim(orphan_run, doc, passage)

    with pytest.raises(sqlite3.IntegrityError):
        upsert_claim(conn, claim, orphan_run)


def test_quote_roundtrip_and_idempotent_upsert(conn):
    quote = Quote(
        symbol=SYMBOL,
        price=Decimal("2900.50"),
        change_pct=1.2,
        as_of=NOW,
        source="nse",
    )

    upsert_quote(conn, quote)
    upsert_quote(conn, quote)

    assert list_quotes(conn, SYMBOL) == [quote]


def test_update_claim_verification_and_list(conn):
    doc = a_document()
    upsert_document(conn, doc)
    passage = a_passage(doc)
    upsert_passage(conn, passage)
    run = RunContext(id=new_run_id(), symbol=SYMBOL, as_of=NOW, mode="live")
    create_run(conn, run)
    claim = a_claim(run.id, doc, passage)
    upsert_claim(conn, claim, run.id)
    rejected = claim.model_copy(
        update={
            "status": "rejected",
            "verification": Verification(
                method="numeric", score=0.0, checked_at=NOW, notes=("bad",)
            ),
        }
    )

    update_claim_verification(conn, rejected)

    assert get_claim(conn, claim.id) == rejected
    assert list_claims(conn, run.id) == [rejected]


def test_update_missing_claim_raises(conn):
    doc = a_document()
    upsert_document(conn, doc)
    passage = a_passage(doc)
    claim = a_claim("run_ffffffffffffffff", doc, passage)

    with pytest.raises(KeyError):
        update_claim_verification(conn, claim)
