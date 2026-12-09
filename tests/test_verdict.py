from datetime import UTC, date, datetime
from decimal import Decimal

from pramaan.domain.models import (
    Argument,
    Forecast,
    Order,
    RiskDecision,
    Thesis,
)
from pramaan.explain.readability import first_sentence, flesch_kincaid_grade
from pramaan.explain.verdict import build_verdict, verdict_text

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
CID = "clm_0123456789abcdef"


def a_forecast():
    return Forecast(
        question="Will DEMO.NS beat NIFTY 50?",
        resolution_rule="Adjusted close comparison",
        horizon_end=date(2027, 1, 6),
        probability=0.62,
        base_rate=0.5,
        base_rate_n=10,
        evidence=(CID,),
        as_of=NOW,
    )


def a_thesis():
    return Thesis(
        statement="Revenue supports a positive view.",
        drivers=(
            Argument(
                text=(
                    "Revenue grew strongly and operating margin expanded, "
                    "which supports the positive case for the company."
                ),
                claim_ids=(CID,),
                kind="thesis",
            ),
        ),
        dissent=(
            Argument(
                text="Growth is contested.",
                claim_ids=(CID,),
                kind="counter",
            ),
        ),
        what_would_change_mind=("A filing showing lower revenue",),
        evidence_gaps=("No cash flow data",),
        claim_ids=(CID,),
    )


def a_risk_decision():
    order = Order(
        symbol="DEMO.NS",
        side="buy",
        quantity=10,
        limit_price=Decimal("100"),
        thesis_id="t-1",
    )
    return RiskDecision(
        decision="allow",
        order=order,
        policy_id="within_limits",
        reasons=("ok",),
        adjusted_quantity=None,
    )


def a_verdict():
    return build_verdict(
        symbol="DEMO.NS",
        forecast=a_forecast(),
        thesis=a_thesis(),
        risk_decisions=(a_risk_decision(),),
    )


def test_verdict_has_sections_and_support():
    verdict = a_verdict()

    assert [section.title for section in verdict.sections] == [
        "Outlook",
        "Why",
        "Dissent",
        "What would change our mind",
        "Risks",
    ]
    assert verdict.sections[0].sentences[0].claim_ids == (CID,)
    assert all(
        sentence.claim_ids
        for section in verdict.sections
        if section.title in ("Outlook", "Why", "Dissent")
        for sentence in section.sentences
    )
    assert "not investment advice" in verdict.disclosures[0]


def test_verdict_text_is_short_and_readable():
    text = verdict_text(a_verdict())

    assert text
    assert flesch_kincaid_grade("The cat sat on the mat.") < 10


def test_first_sentence_stops_at_a_boundary():
    assert first_sentence("One two. Three four.") == "One two."
