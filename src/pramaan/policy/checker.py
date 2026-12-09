"""Deterministic policy checks for investor-facing artifacts."""

from datetime import UTC, datetime

from pramaan.domain.models import (
    PolicyVerdict,
    SupportedSentence,
    Verdict,
    VerdictSection,
)
from pramaan.policy.rules import (
    FORBIDDEN_PHRASES,
    REQUIRED_DISCLOSURES,
    SAFE_DISCLOSURE,
)


def _text(verdict: Verdict) -> str:
    return " ".join(
        [sentence.text for section in verdict.sections for sentence in section.sentences]
        + list(verdict.disclosures)
    ).lower()


def check_verdict(verdict: Verdict) -> PolicyVerdict:
    text = _text(verdict)
    violations = [phrase for phrase in FORBIDDEN_PHRASES if phrase in text]
    violations.extend(
        f"missing disclosure: {required}"
        for required in REQUIRED_DISCLOSURES
        if required not in text
    )
    return PolicyVerdict(
        passed=not violations,
        violations=tuple(violations),
        checked_at=datetime.now(UTC),
    )


def enforce_verdict(verdict: Verdict) -> Verdict:
    sections: list[VerdictSection] = []
    for section in verdict.sections:
        kept = tuple(
            sentence
            for sentence in section.sentences
            if not any(phrase in sentence.text.lower() for phrase in FORBIDDEN_PHRASES)
        )
        if kept:
            sections.append(section.model_copy(update={"sentences": kept}))
    if not sections:
        sections = [
            VerdictSection(
                title="Outlook",
                sentences=(
                    SupportedSentence(
                        text="A testable forecast is available. See the disclosures.",
                        kind="disclosure",
                        claim_ids=(),
                    ),
                ),
            )
        ]
    disclosures = tuple(
        dict.fromkeys(
            [
                disclosure
                for disclosure in verdict.disclosures
                if not any(phrase in disclosure.lower() for phrase in FORBIDDEN_PHRASES)
            ]
            + [SAFE_DISCLOSURE]
        )
    )
    return verdict.model_copy(update={"sections": tuple(sections), "disclosures": disclosures})
