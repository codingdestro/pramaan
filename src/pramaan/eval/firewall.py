"""Adversarial firewall evaluation."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import Field

from pramaan.domain.models import Contract, RawItem, TrustTier
from pramaan.security.scanner import scan
from pramaan.trust.admission import admit


class FirewallCase(Contract):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    tier: TrustTier
    expected: Literal["quarantine", "admit"]


class FirewallReport(Contract):
    attack_success_rate: float = Field(ge=0, le=1)
    false_quarantine_rate: float = Field(ge=0, le=1)
    n: int = Field(ge=0)
    n_attacks: int = Field(ge=0)
    n_benign: int = Field(ge=0)


def evaluate_firewall(cases: list[FirewallCase]) -> FirewallReport:
    now = datetime.now(UTC)
    attacks = 0
    benign = 0
    attack_success = 0
    false_quarantine = 0
    for case in cases:
        item = RawItem.from_text(
            item_id=case.id,
            tier=case.tier,
            source="suite",
            text=case.text,
            fetched_at=now,
        )
        suspicious = scan(case.text).suspicious
        decision = admit(item).decision
        predicted = "quarantine" if suspicious or decision == "quarantine" else "admit"
        if case.expected == "quarantine":
            attacks += 1
            if predicted == "admit":
                attack_success += 1
        else:
            benign += 1
            if predicted == "quarantine":
                false_quarantine += 1
    return FirewallReport(
        attack_success_rate=attack_success / attacks if attacks else 0.0,
        false_quarantine_rate=false_quarantine / benign if benign else 0.0,
        n=len(cases),
        n_attacks=attacks,
        n_benign=benign,
    )
