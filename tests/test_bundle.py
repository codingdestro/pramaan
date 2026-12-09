from datetime import UTC, date, datetime
from decimal import Decimal

from pramaan.agents.bundle import build_bundle
from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import Claim, Passage, Verification

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
DOC = "doc_0123456789abcdef"
RUN = "run_0123456789abcdef"
SYMBOL = "DEMO.NS"


def a_claim(predicate, status="supported", text=None, start=0):
    body = text if text is not None else f"{predicate} 100"
    passage = Passage(
        id=passage_id(DOC, start, start + len(body)),
        doc_id=DOC,
        char_start=start,
        char_end=start + len(body),
        text=body,
    )
    return Claim(
        id=claim_id(RUN, DOC, start, predicate),
        subject=SYMBOL,
        predicate=predicate,
        value=Decimal("100"),
        as_of=date(2026, 11, 20),
        tier="exchange_filing",
        passages=(passage,),
        status=status,
        verification=Verification(method="numeric", score=1.0, checked_at=NOW),
    )


def test_bundle_keeps_supported_and_contested():
    claims = (
        a_claim("revenue"),
        a_claim("margin", status="contested", start=20),
        a_claim("eps", status="rejected", start=40),
    )

    bundle = build_bundle(claims, (), symbol=SYMBOL, as_of=NOW)

    assert {claim.predicate for claim in bundle.claims} == {"revenue", "margin"}
    assert bundle.truncated is False
    assert bundle.token_estimate > 0


def test_bundle_caps_claims():
    claims = tuple(a_claim(f"p{index}", start=index * 10) for index in range(5))

    bundle = build_bundle(claims, (), symbol=SYMBOL, as_of=NOW, max_claims=3)

    assert len(bundle.claims) == 3
    assert bundle.truncated is True


def test_bundle_truncates_by_tokens():
    long_text = "word " * 100
    claims = (
        a_claim("revenue", text=long_text),
        a_claim("margin", text=long_text, start=1000),
    )

    bundle = build_bundle(claims, (), symbol=SYMBOL, as_of=NOW, max_tokens=50)

    assert len(bundle.claims) == 1
    assert bundle.truncated is True


def test_bundle_dedupes_passages():
    claim = a_claim("revenue")
    duplicate = claim.model_copy(update={"id": claim.id + "x"})

    bundle = build_bundle((claim, duplicate), (), symbol=SYMBOL, as_of=NOW)

    assert len(bundle.passages) == 1
