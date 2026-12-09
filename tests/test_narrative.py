from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from pramaan.domain.ids import document_id, new_run_id, passage_id
from pramaan.domain.models import Document, Passage
from pramaan.extraction.narrative import NarrativeExtractor

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "DEMO.NS"


def a_document(text: str) -> Document:
    digest = sha256(text.encode("utf-8")).hexdigest()
    return Document(
        id=document_id("snap", None, digest),
        tier="exchange_filing",
        source="snap",
        url=None,
        title="Demo",
        symbols=(SYMBOL,),
        published_at=NOW,
        fetched_at=NOW,
        content_hash=digest,
        mime="text/plain",
        text=text,
    )


def a_passage(document: Document) -> Passage:
    return Passage(
        id=passage_id(document.id, 0, len(document.text)),
        doc_id=document.id,
        char_start=0,
        char_end=len(document.text),
        text=document.text,
    )


def an_extractor(response: str) -> NarrativeExtractor:
    return NarrativeExtractor(FakeListChatModel(responses=[response]))


def test_valid_fact_becomes_a_claim():
    text = "Revenue grew 12 percent year on year."
    document = a_document(text)
    response = (
        '{"facts":[{"quote":"Revenue grew 12 percent",'
        '"predicate":"Revenue Growth","value":"12","unit":"percent"}]}'
    )

    claims = an_extractor(response).extract(document, a_passage(document), new_run_id())

    assert len(claims) == 1
    claim = claims[0]
    assert claim.predicate == "revenue_growth"
    assert claim.value == Decimal("12")
    assert claim.unit == "percent"
    assert claim.verification.method == "span"
    assert claim.passages[0].text == "Revenue grew 12 percent"
    assert claim.passages[0].char_start == 0


def test_quote_absent_from_the_passage_is_dropped():
    document = a_document("Revenue grew 12 percent year on year.")
    response = (
        '{"facts":[{"quote":"Revenue doubled",'
        '"predicate":"revenue_growth","value":"100","unit":"percent"}]}'
    )

    assert an_extractor(response).extract(document, a_passage(document), new_run_id()) == ()


def test_cross_company_quote_is_dropped():
    document = a_document("SAMPLE.NS reported revenue growth of 8 percent.")
    response = (
        '{"facts":[{"quote":"SAMPLE.NS reported revenue growth",'
        '"predicate":"revenue_growth","value":"8","unit":"percent"}]}'
    )

    assert an_extractor(response).extract(document, a_passage(document), new_run_id()) == ()


def test_invalid_json_returns_nothing():
    document = a_document("Revenue grew 12 percent.")

    assert an_extractor("not json").extract(document, a_passage(document), new_run_id()) == ()


def test_non_numeric_value_stays_text():
    document = a_document("The board approved a buyback of shares.")
    response = (
        '{"facts":[{"quote":"The board approved a buyback",'
        '"predicate":"buyback","value":"approved","unit":""}]}'
    )

    claims = an_extractor(response).extract(document, a_passage(document), new_run_id())

    assert claims[0].value == "approved"
    assert claims[0].unit is None
