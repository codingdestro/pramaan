"""Structured verdict construction."""

from pramaan.domain.models import (
    Forecast,
    RiskDecision,
    SupportedSentence,
    Symbol,
    Thesis,
    Verdict,
    VerdictSection,
)
from pramaan.explain.readability import first_sentence

DISCLOSURE = "Paper trading only. Research and education, not investment advice."


def build_verdict(
    *,
    symbol: Symbol,
    forecast: Forecast,
    thesis: Thesis,
    risk_decisions: tuple[RiskDecision, ...] = (),
    cost_usd: float = 0.0,
) -> Verdict:
    outlook = SupportedSentence(
        text=(
            f"{forecast.probability:.0%} chance that {symbol} beats NIFTY 50 "
            f"by {forecast.horizon_end.isoformat()}."
        ),
        kind="claim",
        claim_ids=forecast.evidence,
    )
    sections = [VerdictSection(title="Outlook", sentences=(outlook,))]
    drivers = tuple(
        SupportedSentence(
            text=first_sentence(driver.text),
            kind="claim",
            claim_ids=driver.claim_ids,
        )
        for driver in thesis.drivers
    )
    if drivers:
        sections.append(VerdictSection(title="Why", sentences=drivers))
    dissent = tuple(
        SupportedSentence(
            text=first_sentence(item.text),
            kind="claim",
            claim_ids=item.claim_ids,
        )
        for item in thesis.dissent
    )
    if dissent:
        sections.append(VerdictSection(title="Dissent", sentences=dissent))
    changes = tuple(
        SupportedSentence(text=first_sentence(item), kind="disclosure", claim_ids=())
        for item in thesis.what_would_change_mind
        if item.strip()
    )
    if changes:
        sections.append(VerdictSection(title="What would change our mind", sentences=changes))
    risks = [
        SupportedSentence(
            text=f"Risk policy {decision.policy_id} applies.",
            kind="risk",
            risk_policy_ids=(decision.policy_id,),
        )
        for decision in risk_decisions
    ]
    risks.extend(
        SupportedSentence(text=first_sentence(gap), kind="disclosure", claim_ids=())
        for gap in thesis.evidence_gaps
        if gap.strip()
    )
    if risks:
        sections.append(VerdictSection(title="Risks", sentences=tuple(risks)))
    return Verdict(
        symbol=symbol,
        forecast=forecast,
        thesis=thesis,
        sections=tuple(sections),
        disclosures=(DISCLOSURE,),
        cost_usd=cost_usd,
    )


def verdict_text(verdict: Verdict) -> str:
    return " ".join(sentence.text for section in verdict.sections for sentence in section.sentences)
