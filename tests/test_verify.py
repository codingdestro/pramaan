from datetime import UTC, date, datetime
from decimal import Decimal

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import Claim, Passage, Verification
from pramaan.verify.claims import (
    ClaimVerifier,
    EntailmentResult,
    LlmEntailment,
    verify_claims,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
RUN = "run_0123456789abcdef"
DOC = "doc_0123456789abcdef"
SYMBOL = "DEMO.NS"
RUN_DATE = date(2026, 12, 9)


def a_passage(text="Revenue | 1200 | crore", start=0):
    return Passage(
        id=passage_id(DOC, start, start + len(text)),
        doc_id=DOC,
        char_start=start,
        char_end=start + len(text),
        text=text,
    )


def a_claim(
    value=Decimal("1200"),
    method="numeric",
    as_of=date(2026, 11, 20),
    passages=None,
    predicate="revenue",
):
    passage = (passages or (a_passage(),))[0]
    return Claim(
        id=claim_id(RUN, DOC, passage.char_start, predicate),
        subject=SYMBOL,
        predicate=predicate,
        value=value,
        unit="crore",
        as_of=as_of,
        tier="exchange_filing",
        passages=(passage,),
        status="extracted",
        verification=Verification(method=method, score=1.0, checked_at=NOW),
    )


class FakeEntailment:
    def __init__(self, label, score=0.9):
        self.label = label
        self.score = score
        self.calls = 0

    def check(self, premise, hypothesis):
        self.calls += 1
        return EntailmentResult(label=self.label, score=self.score, reason="fake")


def test_numeric_match_is_supported():
    verified = ClaimVerifier().verify(a_claim(), RUN_DATE)

    assert verified.status == "supported"
    assert verified.verification.method == "numeric"


def test_numeric_mismatch_is_rejected():
    verified = ClaimVerifier().verify(a_claim(value=Decimal("999")), RUN_DATE)

    assert verified.status == "rejected"
    assert "not present" in verified.verification.notes[0]


def test_future_claim_is_rejected():
    verified = ClaimVerifier().verify(a_claim(as_of=date(2027, 1, 1)), RUN_DATE)

    assert verified.status == "rejected"


def test_numeric_claims_skip_entailment():
    fake = FakeEntailment("contradicted")

    verified = ClaimVerifier(fake).verify(a_claim(), RUN_DATE)

    assert verified.status == "supported"
    assert fake.calls == 0


def test_entailed_narrative_is_supported():
    claim = a_claim(
        value="Revenue grew 12 percent",
        method="span",
        passages=(a_passage("Revenue grew 12 percent year on year."),),
    )
    fake = FakeEntailment("entailed")

    verified = ClaimVerifier(fake).verify(claim, RUN_DATE)

    assert verified.status == "supported"
    assert verified.verification.method == "entailment"
    assert fake.calls == 1


def test_neutral_narrative_is_contested():
    claim = a_claim(
        value="Revenue grew 12 percent",
        method="span",
        passages=(a_passage("Revenue grew 12 percent year on year."),),
    )

    verified = ClaimVerifier(FakeEntailment("neutral")).verify(claim, RUN_DATE)

    assert verified.status == "contested"


def test_contradicted_narrative_is_rejected():
    claim = a_claim(
        value="Revenue grew 12 percent",
        method="span",
        passages=(a_passage("Revenue grew 12 percent year on year."),),
    )

    verified = ClaimVerifier(FakeEntailment("contradicted")).verify(claim, RUN_DATE)

    assert verified.status == "rejected"


def test_llm_entailment_parses_json():
    model = FakeListChatModel(responses=['{"label":"entailed","score":0.8,"reason":"ok"}'])

    result = LlmEntailment(model).check("Revenue grew 12 percent.", "revenue_growth: 12")

    assert result.label == "entailed"
    assert result.score == 0.8


def test_llm_entailment_defaults_to_neutral_on_bad_json():
    model = FakeListChatModel(responses=["no json here"])

    result = LlmEntailment(model).check("premise", "hypothesis")

    assert result.label == "neutral"
    assert result.score == 0.0


def test_verify_claims_preserves_order():
    claims = (
        a_claim(predicate="revenue"),
        a_claim(value=Decimal("999"), predicate="profit"),
    )

    verified = verify_claims(claims, RUN_DATE)

    assert [claim.predicate for claim in verified] == ["revenue", "profit"]
