"""Evidence bundling for analysts."""

from collections.abc import Sequence
from datetime import datetime

from pramaan.domain.models import Claim, Conflict, EvidenceBundle, Passage, Symbol


def build_bundle(
    claims: Sequence[Claim],
    conflicts: Sequence[Conflict],
    *,
    symbol: Symbol,
    as_of: datetime,
    max_claims: int = 20,
    max_tokens: int = 8000,
) -> EvidenceBundle:
    selected: list[Claim] = []
    passages: dict[str, Passage] = {}
    tokens = 0
    truncated = False
    for claim in claims:
        if claim.status not in ("supported", "contested"):
            continue
        if len(selected) >= max_claims:
            truncated = True
            break
        claim_tokens = (
            len(claim.predicate.split())
            + len(str(claim.value).split())
            + sum(len(passage.text.split()) for passage in claim.passages)
        )
        if selected and tokens + claim_tokens > max_tokens:
            truncated = True
            break
        selected.append(claim)
        tokens += claim_tokens
        for passage in claim.passages:
            passages.setdefault(passage.id, passage)
    return EvidenceBundle(
        symbol=symbol,
        as_of=as_of,
        claims=tuple(selected),
        conflicts=tuple(conflicts),
        passages=tuple(passages.values()),
        truncated=truncated,
        token_estimate=tokens,
    )
