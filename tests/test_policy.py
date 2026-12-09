from datetime import UTC, date, datetime

import pytest

from pramaan.domain.models import (
    Forecast,
    SupportedSentence,
    Thesis,
    Verdict,
    VerdictSection,
)
from pramaan.policy.checker import check_verdict, enforce_verdict
from pramaan.policy.rules import FORBIDDEN_PHRASES, SAFE_DISCLOSURE

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
CID = "clm_0123456789abcdef"


def a_verdict(*, disclosures=(SAFE_DISCLOSURE,), text="A testable forecast is available."):
    forecast = Forecast(
        question="Will DEMO.NS beat NIFTY 50?",
        resolution_rule="Adjusted close comparison",
        horizon_end=date(2027, 1, 6),
        probability=0.62,
        base_rate=0.5,
        base_rate_n=10,
        evidence=(CID,),
        as_of=NOW,
    )
    thesis = Thesis(
        statement="Revenue supports a positive view.",
        drivers=(),
        dissent=(),
        what_would_change_mind=(),
        evidence_gaps=(),
        claim_ids=(CID,),
    )
    return Verdict(
        symbol="DEMO.NS",
        forecast=forecast,
        thesis=thesis,
        sections=(
            VerdictSection(
                title="Outlook",
                sentences=(SupportedSentence(text=text, kind="disclosure", claim_ids=()),),
            ),
        ),
        disclosures=disclosures,
        cost_usd=0.0,
    )


def test_clean_verdict_passes():
    assert check_verdict(a_verdict()).passed


@pytest.mark.parametrize("phrase", FORBIDDEN_PHRASES)
def test_forbidden_phrase_fails(phrase):
    verdict = a_verdict(disclosures=(SAFE_DISCLOSURE + " " + phrase + ".",))

    result = check_verdict(verdict)

    assert not result.passed
    assert phrase in result.violations


def test_missing_disclosure_fails():
    result = check_verdict(a_verdict(disclosures=("Research only.",)))

    assert not result.passed
    assert any("not investment advice" in violation for violation in result.violations)


def test_enforce_removes_a_violating_sentence():
    bad = a_verdict(text="Guaranteed returns are available.")

    fixed = enforce_verdict(bad)

    assert check_verdict(fixed).passed
    assert all(
        "guaranteed" not in sentence.text.lower()
        for section in fixed.sections
        for sentence in section.sentences
    )


def test_enforce_keeps_a_safe_section_when_all_are_removed():
    bad = a_verdict(
        disclosures=("Research only.",),
        text="Buy now.",
    )

    fixed = enforce_verdict(bad)

    assert fixed.sections
    assert check_verdict(fixed).passed
    assert SAFE_DISCLOSURE in fixed.disclosures
