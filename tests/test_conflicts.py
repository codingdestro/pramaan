from datetime import UTC, date, datetime
from decimal import Decimal

from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import Claim, Passage, Verification
from pramaan.verify.conflicts import apply_conflicts

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
RUN = "run_0123456789abcdef"
DOC = "doc_0123456789abcdef"
SYMBOL = "DEMO.NS"


def a_claim(value, start, predicate="revenue", as_of=date(2026, 11, 20)):
    text = f"Revenue | {value} | crore"
    passage = Passage(
        id=passage_id(DOC, start, start + len(text)),
        doc_id=DOC,
        char_start=start,
        char_end=start + len(text),
        text=text,
    )
    return Claim(
        id=claim_id(RUN, DOC, start, predicate),
        subject=SYMBOL,
        predicate=predicate,
        value=value,
        unit="crore",
        as_of=as_of,
        tier="exchange_filing",
        passages=(passage,),
        status="supported",
        verification=Verification(method="numeric", score=1.0, checked_at=NOW),
    )


def test_different_values_mark_both_contested():
    first = a_claim(Decimal("1200"), 0)
    second = a_claim(Decimal("1300"), 40)

    claims, conflicts = apply_conflicts((first, second))

    assert len(conflicts) == 1
    assert conflicts[0].claim_ids == (first.id, second.id)
    assert conflicts[0].values == ("1200", "1300")
    assert {claim.status for claim in claims} == {"contested"}


def test_same_value_has_no_conflict():
    first = a_claim(Decimal("1200"), 0)
    second = a_claim(Decimal("1200"), 40)

    claims, conflicts = apply_conflicts((first, second))

    assert conflicts == ()
    assert {claim.status for claim in claims} == {"supported"}


def test_different_dates_have_no_conflict():
    first = a_claim(Decimal("1200"), 0)
    second = a_claim(Decimal("1300"), 40, as_of=date(2026, 8, 14))

    _, conflicts = apply_conflicts((first, second))

    assert conflicts == ()
