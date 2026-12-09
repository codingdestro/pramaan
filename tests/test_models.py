from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from pramaan.domain.models import (
    Admission,
    Claim,
    Forecast,
    Order,
    Passage,
    RawItem,
    Verification,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def make_passage(**overrides):
    data = {
        "doc_id": "doc_0123456789abcdef",
        "char_start": 0,
        "char_end": 5,
        "text": "hello",
    }
    data.update(overrides)
    return Passage(**data)


def make_claim(**overrides):
    data = {
        "id": "clm_0123456789abcdef",
        "subject": "RELIANCE.NS",
        "predicate": "revenue",
        "value": Decimal("100"),
        "as_of": date(2026, 12, 9),
        "tier": "exchange_filing",
        "passages": (make_passage(),),
        "status": "supported",
        "verification": Verification(method="span", score=1.0, checked_at=NOW),
    }
    data.update(overrides)
    return Claim(**data)


def make_forecast(**overrides):
    data = {
        "question": "Will RELIANCE.NS beat NIFTY 50 over 4 weeks?",
        "resolution_rule": "Adjusted close comparison",
        "horizon_end": date(2027, 1, 7),
        "probability": 0.62,
        "base_rate": 0.48,
        "evidence": ("clm_0123456789abcdef",),
        "as_of": NOW,
    }
    data.update(overrides)
    return Forecast(**data)


def test_claim_requires_a_passage():
    with pytest.raises(ValidationError):
        make_claim(passages=())


def test_passage_offsets_must_be_ordered():
    with pytest.raises(ValidationError):
        make_passage(char_start=5, char_end=5)


def test_forecast_rejects_certainty():
    for probability in (0.0, 1.0):
        with pytest.raises(ValidationError):
            make_forecast(probability=probability)


def test_forecast_requires_evidence():
    with pytest.raises(ValidationError):
        make_forecast(evidence=())


def test_forecast_horizon_must_be_after_as_of():
    with pytest.raises(ValidationError):
        make_forecast(horizon_end=NOW.date())


def test_base_rate_bounds():
    with pytest.raises(ValidationError):
        make_forecast(base_rate=1.5)


def test_order_quantity_is_positive():
    with pytest.raises(ValidationError):
        Order(
            symbol="RELIANCE.NS",
            side="buy",
            quantity=0,
            limit_price=Decimal("2900"),
            thesis_id="t-1",
        )


def test_extra_fields_are_rejected():
    with pytest.raises(ValidationError):
        make_passage(unexpected="value")


def test_admission_requires_a_reason():
    with pytest.raises(ValidationError):
        Admission(item_id="i-1", tier="social", decision="quarantine", reasons=())


def test_raw_item_hash_is_stable():
    a = RawItem.from_text(
        item_id="a", tier="social", source="test", text="same text", fetched_at=NOW
    )
    b = RawItem.from_text(
        item_id="b", tier="social", source="test", text="same text", fetched_at=NOW
    )
    c = RawItem.from_text(
        item_id="c", tier="social", source="test", text="other text", fetched_at=NOW
    )
    assert a.content_hash == b.content_hash
    assert a.content_hash != c.content_hash
