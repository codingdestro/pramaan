import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from pramaan.agents.bundle import build_bundle
from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import (
    Argument,
    Claim,
    Passage,
    Refusal,
    Thesis,
    Verification,
)
from pramaan.forecast.base_rate import compute_base_rate
from pramaan.forecast.forecast import Forecaster

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
DOC = "doc_0123456789abcdef"
RUN = "run_0123456789abcdef"
SYMBOL = "DEMO.NS"


def a_bundle():
    text = "Revenue grew 12 percent"
    passage = Passage(
        id=passage_id(DOC, 0, len(text)),
        doc_id=DOC,
        char_start=0,
        char_end=len(text),
        text=text,
    )
    claim = Claim(
        id=claim_id(RUN, DOC, 0, "revenue"),
        subject=SYMBOL,
        predicate="revenue",
        value=Decimal("1200"),
        as_of=date(2026, 11, 20),
        tier="exchange_filing",
        passages=(passage,),
        status="supported",
        verification=Verification(method="numeric", score=1.0, checked_at=NOW),
    )
    return build_bundle((claim,), (), symbol=SYMBOL, as_of=NOW)


def a_thesis(claim_id_value):
    argument = Argument(
        text="Revenue grew",
        claim_ids=(claim_id_value,),
        kind="thesis",
    )
    return Thesis(
        statement="Revenue supports a positive view.",
        drivers=(argument,),
        dissent=(),
        what_would_change_mind=(),
        evidence_gaps=(),
        claim_ids=(claim_id_value,),
    )


def a_response(claim_id_value, probability=0.62):
    return json.dumps(
        {
            "probability": probability,
            "evidence": [claim_id_value],
            "rationale": "Revenue supports the base rate.",
        }
    )


def test_base_rate_is_hand_computable():
    rate, n = compute_base_rate([True, False, True])

    assert rate == pytest.approx(2 / 3)
    assert n == 3


def test_empty_base_rate_defaults_to_half():
    assert compute_base_rate([]) == (0.5, 0)


def test_valid_forecast():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    model = FakeListChatModel(responses=[a_response(cid)])

    result = Forecaster(model).forecast(
        bundle,
        a_thesis(cid),
        base_rate=0.48,
        base_rate_n=25,
        as_of=NOW,
    )

    assert not isinstance(result, Refusal)
    assert result.probability == pytest.approx(0.62)
    assert result.base_rate == pytest.approx(0.48)
    assert result.base_rate_n == 25
    assert result.evidence == (cid,)
    assert result.horizon_end > NOW.date()


def test_probability_is_clamped():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    model = FakeListChatModel(responses=[a_response(cid, probability=0.999)])

    result = Forecaster(model).forecast(
        bundle, a_thesis(cid), base_rate=0.5, base_rate_n=1, as_of=NOW
    )

    assert not isinstance(result, Refusal)
    assert result.probability == pytest.approx(0.95)


def test_missing_evidence_is_a_refusal():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    response = json.dumps({"probability": 0.6, "evidence": [], "rationale": "x"})
    model = FakeListChatModel(responses=[response, response])

    result = Forecaster(model).forecast(
        bundle, a_thesis(cid), base_rate=0.5, base_rate_n=1, as_of=NOW
    )

    assert isinstance(result, Refusal)


def test_unknown_claim_is_a_refusal():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    response = a_response("clm_ffffffffffffffff")
    model = FakeListChatModel(responses=[response, response])

    result = Forecaster(model).forecast(
        bundle, a_thesis(cid), base_rate=0.5, base_rate_n=1, as_of=NOW
    )

    assert isinstance(result, Refusal)


def test_invalid_json_is_a_refusal():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    model = FakeListChatModel(responses=["not json", "not json"])

    result = Forecaster(model).forecast(
        bundle, a_thesis(cid), base_rate=0.5, base_rate_n=1, as_of=NOW
    )

    assert isinstance(result, Refusal)
