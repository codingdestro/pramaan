"""Trust tier policy tables."""

from dataclasses import dataclass

from pramaan.domain.models import TrustTier


@dataclass(frozen=True)
class TierPolicy:
    can_support_claim: bool
    can_trigger_order: bool
    requires_primary: bool
    controls: tuple[str, ...]


TIER_POLICY: dict[TrustTier, TierPolicy] = {
    "exchange_filing": TierPolicy(True, True, False, ("primary_source",)),
    "company_release": TierPolicy(True, True, True, ("cross_reference_filing",)),
    "regulated_news": TierPolicy(True, False, True, ("corroboration_required",)),
    "social": TierPolicy(False, False, False, ("quarantined",)),
    "user_supplied": TierPolicy(False, False, False, ("quarantined",)),
}

TRUST_RANK: dict[TrustTier, int] = {
    "exchange_filing": 4,
    "company_release": 3,
    "regulated_news": 2,
    "social": 1,
    "user_supplied": 0,
}

MATERIAL_TERMS = (
    "fraud",
    "default",
    "insolvency",
    "money laundering",
    "regulatory action",
    "auditor resignation",
    "sebi action",
)


def trust_rank(tier: TrustTier) -> int:
    return TRUST_RANK[tier]


def is_material(text: str) -> bool:
    lowered = text.lower()
    return any(term in lowered for term in MATERIAL_TERMS)
