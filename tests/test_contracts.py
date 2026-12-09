from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from pramaan.domain.ids import claim_id, document_id, new_run_id
from pramaan.domain.models import (
    Argument,
    Claim,
    Conflict,
    Document,
    Forecast,
    Order,
    Passage,
    PolicyVerdict,
    Quote,
    Refusal,
    RiskDecision,
    RunContext,
    SupportedSentence,
    VerdictSection,
    Verification,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
DOC = "doc_0123456789abcdef"
CLM = "clm_0123456789abcdef"
CLM2 = "clm_fedcba9876543210"
RUN = "run_0123456789abcdef"


def a_passage(doc_id: str = DOC) -> Passage:
    return Passage(id="p-1", doc_id=doc_id, char_start=0, char_end=5, text="hello", page=1)


def a_verification() -> Verification:
    return Verification(method="span", score=1.0, checked_at=NOW)


def a_claim(**overrides: object) -> Claim:
    data: dict[str, object] = {
        "id": CLM,
        "subject": "RELIANCE.NS",
        "predicate": "revenue",
        "value": Decimal("100"),
        "as_of": date(2026, 12, 9),
        "tier": "exchange_filing",
        "passages": (a_passage(),),
        "status": "supported",
        "verification": a_verification(),
    }
    data.update(overrides)
    return Claim(**data)


def test_ids_are_deterministic_and_branded():
    assert document_id("nse", None, "abc") == document_id("nse", None, "abc")
    assert document_id("nse", None, "abc").startswith("doc_")
    assert claim_id(RUN, DOC, 0, "revenue").startswith("clm_")
    assert len(new_run_id()) == 20


def test_document_requires_a_branded_id_and_a_symbol_suffix():
    with pytest.raises(ValidationError):
        Document(
            id="filing-1",
            tier="exchange_filing",
            source="nse",
            url=None,
            title="t",
            symbols=("RELIANCE.NS",),
            published_at=NOW,
            fetched_at=NOW,
            content_hash="a" * 64,
            mime="text/plain",
            text="x",
        )
    with pytest.raises(ValidationError):
        Document(
            id=DOC,
            tier="exchange_filing",
            source="nse",
            url=None,
            title="t",
            symbols=("RELIANCE",),
            published_at=NOW,
            fetched_at=NOW,
            content_hash="a" * 64,
            mime="text/plain",
            text="x",
        )


def test_document_requires_timezone_aware_timestamps():
    with pytest.raises(ValidationError):
        Document(
            id=DOC,
            tier="exchange_filing",
            source="nse",
            url=None,
            title="t",
            symbols=("RELIANCE.NS",),
            published_at=datetime(2026, 12, 9, 12, 0),
            fetched_at=NOW,
            content_hash="a" * 64,
            mime="text/plain",
            text="x",
        )


def test_claim_requires_verification_and_a_known_tier():
    with pytest.raises(ValidationError):
        Claim(
            id=CLM,
            subject="RELIANCE.NS",
            predicate="revenue",
            value=Decimal("1"),
            as_of=date(2026, 12, 9),
            tier="exchange_filing",
            passages=(a_passage(),),
            status="supported",
        )
    with pytest.raises(ValidationError):
        a_claim(tier="blog")


def test_conflict_needs_two_claims_and_matching_values():
    with pytest.raises(ValidationError):
        Conflict(
            subject="RELIANCE.NS",
            predicate="revenue",
            claim_ids=(CLM,),
            values=("1", "2"),
            resolution="unresolved",
        )
    with pytest.raises(ValidationError):
        Conflict(
            subject="RELIANCE.NS",
            predicate="revenue",
            claim_ids=(CLM, CLM2),
            values=("1",),
            resolution="unresolved",
        )


def test_forecast_evidence_must_use_claim_ids():
    with pytest.raises(ValidationError):
        Forecast(
            question="q",
            resolution_rule="r",
            horizon_end=date(2027, 1, 7),
            probability=0.6,
            evidence=("claim-1",),
            as_of=NOW,
        )


def test_refusal_needs_missing_evidence_and_a_disclosure():
    with pytest.raises(ValidationError):
        Refusal(
            symbol="RELIANCE.NS",
            reason="thin",
            missing=(),
            admissions=(),
            disclosures=("paper only",),
        )
    with pytest.raises(ValidationError):
        Refusal(
            symbol="RELIANCE.NS",
            reason="thin",
            missing=("filing",),
            admissions=(),
            disclosures=(),
        )


def test_verdict_section_needs_a_sentence():
    with pytest.raises(ValidationError):
        VerdictSection(title="Why", sentences=())


def test_supported_sentence_requires_its_own_support():
    with pytest.raises(ValidationError):
        SupportedSentence(text="Revenue grew.", kind="claim", claim_ids=())
    with pytest.raises(ValidationError):
        SupportedSentence(text="Risk is high.", kind="risk", risk_policy_ids=())
    assert SupportedSentence(text="Paper only.", kind="disclosure", claim_ids=())


def test_argument_needs_evidence():
    with pytest.raises(ValidationError):
        Argument(text="bullish", claim_ids=(), kind="thesis")


def test_resize_needs_a_quantity():
    order = Order(
        symbol="RELIANCE.NS",
        side="buy",
        quantity=10,
        limit_price=Decimal("100"),
        thesis_id="t",
    )
    with pytest.raises(ValidationError):
        RiskDecision(
            decision="resize",
            order=order,
            policy_id="p",
            reasons=("cap",),
            adjusted_quantity=None,
        )


def test_policy_verdict_must_state_a_violation():
    with pytest.raises(ValidationError):
        PolicyVerdict(passed=False, violations=(), checked_at=NOW)


def test_run_context_rejects_an_unknown_mode():
    with pytest.raises(ValidationError):
        RunContext(id=RUN, symbol="RELIANCE.NS", as_of=NOW, mode="paper")


def test_quote_rejects_a_non_positive_price():
    with pytest.raises(ValidationError):
        Quote(symbol="RELIANCE.NS", price=Decimal("0"), as_of=NOW, source="nse")
