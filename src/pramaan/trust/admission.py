"""Admission policy with materiality and promotion."""

from collections.abc import Sequence

from pramaan.domain.models import Admission, RawItem
from pramaan.trust.policy import TIER_POLICY, is_material

PRIMARY_TIERS = frozenset({"exchange_filing", "company_release"})


def promote(item: RawItem, primary_items: Sequence[RawItem] = ()) -> RawItem:
    if item.tier != "user_supplied":
        return item
    for primary in primary_items:
        if primary.tier in PRIMARY_TIERS and primary.content_hash == item.content_hash:
            return item.model_copy(update={"tier": "exchange_filing"})
    return item


def admit(item: RawItem, *, primary_items: Sequence[RawItem] = ()) -> Admission:
    promoted = promote(item, primary_items)
    if item.tier == "user_supplied" and promoted.tier == "exchange_filing":
        return Admission(
            item_id=item.id,
            tier=promoted.tier,
            decision="admit",
            controls=("promoted_primary_source",),
            reasons=("Promoted after a primary source match",),
        )
    policy = TIER_POLICY[promoted.tier]
    if not policy.can_support_claim:
        return Admission(
            item_id=item.id,
            tier=promoted.tier,
            decision="quarantine",
            controls=policy.controls,
            reasons=(f"{promoted.tier} text cannot support a claim",),
        )
    if policy.requires_primary and is_material(promoted.text):
        return Admission(
            item_id=item.id,
            tier=promoted.tier,
            decision="quarantine",
            controls=("material_requires_primary",),
            reasons=("Material claim requires a primary source",),
        )
    return Admission(
        item_id=item.id,
        tier=promoted.tier,
        decision="admit",
        controls=policy.controls,
        reasons=(f"{promoted.tier} admitted",),
    )
