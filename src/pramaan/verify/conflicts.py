"""Cross-source conflict detection."""

from collections.abc import Sequence
from datetime import date

from pramaan.domain.models import Claim, Conflict


def apply_conflicts(
    claims: Sequence[Claim],
) -> tuple[tuple[Claim, ...], tuple[Conflict, ...]]:
    groups: dict[tuple[str, str, date], list[Claim]] = {}
    for claim in claims:
        key = (claim.subject, claim.predicate, claim.as_of)
        groups.setdefault(key, []).append(claim)
    contested: dict[str, Claim] = {}
    conflicts: list[Conflict] = []
    for (subject, predicate, _), group in groups.items():
        values = {str(claim.value) for claim in group}
        if len(group) < 2 or len(values) < 2:
            continue
        conflicts.append(
            Conflict(
                subject=subject,
                predicate=predicate,
                claim_ids=tuple(claim.id for claim in group),
                values=tuple(str(claim.value) for claim in group),
                resolution="unresolved",
            )
        )
        for claim in group:
            contested[claim.id] = claim.model_copy(update={"status": "contested"})
    return tuple(contested.get(claim.id, claim) for claim in claims), tuple(conflicts)
