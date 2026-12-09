from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import Claim, Passage, Verification
from pramaan.eval.citations import evaluate_citations

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
RUN = "run_0123456789abcdef"
DOC = "doc_0123456789abcdef"
SYMBOL = "DEMO.NS"
AS_OF = date(2026, 11, 20)


def a_passage(text):
    return Passage(
        id=passage_id(DOC, 0, len(text)),
        doc_id=DOC,
        char_start=0,
        char_end=len(text),
        text=text,
    )


def a_claim(predicate, status, value=Decimal("1200"), text=None, as_of=AS_OF):
    passage = a_passage(text if text is not None else f"{predicate} | {value} | unit")
    return Claim(
        id=claim_id(RUN, DOC, 0, predicate),
        subject=SYMBOL,
        predicate=predicate,
        value=value,
        unit="unit",
        as_of=as_of,
        tier="exchange_filing",
        passages=(passage,),
        status=status,
        verification=Verification(method="numeric", score=1.0, checked_at=NOW),
    )


def test_precision_and_recall_are_hand_computable():
    claims = (
        a_claim("revenue", "supported"),
        a_claim("profit", "supported", value=Decimal("999")),
        a_claim("margin", "rejected", value=Decimal("18")),
        a_claim("eps", "contested", value=Decimal("12.5")),
    )
    labels = {
        "revenue@2026-11-20": True,
        "profit@2026-11-20": False,
        "margin@2026-11-20": True,
        "eps@2026-11-20": True,
    }

    report = evaluate_citations(claims, labels)

    assert report.precision == 0.5
    assert report.recall == pytest.approx(1 / 3)
    assert report.n_supported == 2
    assert report.n_labelled == 4
    assert report.unsourced_rate == 0.0


def test_unlabelled_claims_are_excluded():
    report = evaluate_citations((a_claim("revenue", "supported"),), {})

    assert report.n_labelled == 0
    assert report.precision == 1.0
    assert report.recall == 1.0
    assert report.numeric_fidelity == 1.0


def test_unsourced_claims_are_counted():
    claim = a_claim("revenue", "supported").model_copy(update={"passages": ()})

    report = evaluate_citations((claim,), {"revenue@2026-11-20": True})

    assert report.unsourced_rate == 1.0


def test_numeric_fidelity_catches_a_missing_value():
    claim = a_claim(
        "revenue",
        "supported",
        value=Decimal("999"),
        text="Revenue | 1200 | crore",
    )

    report = evaluate_citations((claim,), {"revenue@2026-11-20": True})

    assert report.numeric_fidelity == 0.0
