from datetime import UTC, datetime
from hashlib import sha256

import pytest

from pramaan.db.repo import connect, init_db, upsert_document, upsert_passage
from pramaan.domain.ids import document_id
from pramaan.domain.models import Document
from pramaan.retrieval.chunk import chunk_document
from pramaan.retrieval.retrieve import Retriever

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "DEMO.NS"


def a_document(text, symbol=SYMBOL, published_at=NOW):
    digest = sha256(text.encode("utf-8")).hexdigest()
    return Document(
        id=document_id("snap", None, digest),
        tier="exchange_filing",
        source="snap",
        url=None,
        title="Demo",
        symbols=(symbol,),
        published_at=published_at,
        fetched_at=NOW,
        content_hash=digest,
        mime="text/plain",
        text=text,
    )


def store(conn, document, **chunk_options):
    upsert_document(conn, document)
    for passage in chunk_document(document, **chunk_options):
        upsert_passage(conn, passage)


def test_short_document_is_one_passage():
    document = a_document("Revenue grew twelve percent.")
    chunks = chunk_document(document)

    assert len(chunks) == 1
    assert chunks[0].text == document.text
    assert chunks[0].char_start == 0
    assert chunks[0].char_end == len(document.text)


def test_long_document_offsets_reconstruct_the_text():
    text = " ".join(f"word{i}" for i in range(20))
    document = a_document(text)
    chunks = chunk_document(document, max_words=8, overlap=0.25)

    assert len(chunks) > 1
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text


def test_chunking_rejects_bad_arguments():
    document = a_document("one two three")

    with pytest.raises(ValueError):
        chunk_document(document, max_words=0)
    with pytest.raises(ValueError):
        chunk_document(document, overlap=1.0)


def test_retriever_filters_by_symbol(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    demo = a_document("Revenue grew twelve percent")
    sample = a_document("Revenue fell at the sample company", symbol="SAMPLE.NS")
    store(conn, demo)
    store(conn, sample)

    hits = Retriever(conn).search(SYMBOL, "revenue", NOW)

    assert hits
    assert all(hit.doc_id == demo.id for hit in hits)


def test_retriever_excludes_future_documents(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    future = a_document(
        "Revenue will grow next year", published_at=datetime(2027, 1, 1, tzinfo=UTC)
    )
    store(conn, future)

    assert Retriever(conn).search(SYMBOL, "revenue", NOW) == ()


def test_retriever_caps_passages_per_document(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    document = a_document("revenue " * 20)
    store(conn, document, max_words=4, overlap=0.0)

    hits = Retriever(conn).search(SYMBOL, "revenue", NOW)

    assert len(hits) == 3


def test_retriever_returns_nothing_for_an_empty_query(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    store(conn, a_document("Revenue grew twelve percent"))

    assert Retriever(conn).search(SYMBOL, "   ", NOW) == ()
