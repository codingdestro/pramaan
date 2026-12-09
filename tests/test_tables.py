from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from pramaan.domain.ids import document_id, new_run_id
from pramaan.domain.models import Document
from pramaan.extraction import extract_claims

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "DEMO.NS"
XBRL_FIXTURE = Path(__file__).parent / "fixtures" / "xbrl" / "demo.xml"


def a_document(text, mime="text/plain"):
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
        mime=mime,
        text=text,
    )


def by_predicate(claims):
    return {claim.predicate: claim for claim in claims}


def test_pipe_table_extracts_decimal_claims():
    text = "Demo table.\nMetric | Value | Unit\nRevenue | 1200 | crore\nNet Profit | 140 | crore\n"

    claims = by_predicate(extract_claims(a_document(text), new_run_id()))

    assert claims["revenue"].value == Decimal("1200")
    assert claims["revenue"].unit == "crore"
    assert claims["net_profit"].value == Decimal("140")
    assert claims["revenue"].verification.method == "numeric"
    assert claims["revenue"].passages[0].text.startswith("Revenue")


def test_csv_table_extracts_claims():
    text = "metric,value,unit\nRevenue,1200,crore\nEPS,12.5,rupees\n"

    claims = by_predicate(extract_claims(a_document(text, mime="text/csv"), new_run_id()))

    assert claims["revenue"].value == Decimal("1200")
    assert claims["eps"].value == Decimal("12.5")


def test_invalid_numbers_are_skipped():
    text = "Metric | Value | Unit\nRevenue | n/a | crore\n"

    assert extract_claims(a_document(text), new_run_id()) == ()


def test_xbrl_facts_are_extracted():
    text = XBRL_FIXTURE.read_text(encoding="utf-8")

    claims = by_predicate(extract_claims(a_document(text, mime="application/xml"), new_run_id()))

    assert claims["revenue"].value == Decimal("12000000000")
    assert claims["revenue"].unit == "INR"
    assert claims["revenue"].as_of == date(2026, 9, 30)
    assert claims["net_profit"].value == Decimal("1400000000")


def test_document_without_symbols_yields_no_claims():
    document = a_document("Metric | Value | Unit\nRevenue | 1200 | crore\n")
    without_symbols = document.model_copy(update={"symbols": ()})

    assert extract_claims(without_symbols, new_run_id()) == ()
