"""Citation quality metrics over labelled claims."""

from collections.abc import Mapping, Sequence
from decimal import Decimal

from pydantic import Field

from pramaan.domain.models import Claim, Contract
from pramaan.verify.claims import number_in_text


def claim_key(claim: Claim) -> str:
    return f"{claim.predicate}@{claim.as_of.isoformat()}"


class CitationReport(Contract):
    precision: float = Field(ge=0, le=1)
    recall: float = Field(ge=0, le=1)
    unsourced_rate: float = Field(ge=0, le=1)
    numeric_fidelity: float = Field(ge=0, le=1)
    n_claims: int = Field(ge=0)
    n_labelled: int = Field(ge=0)
    n_supported: int = Field(ge=0)


def evaluate_citations(claims: Sequence[Claim], labels: Mapping[str, bool]) -> CitationReport:
    labelled = [claim for claim in claims if claim_key(claim) in labels]
    supported = [claim for claim in labelled if claim.status == "supported"]
    true_positives = [claim for claim in supported if labels[claim_key(claim)]]
    positives = [claim for claim in labelled if labels[claim_key(claim)]]
    unsourced = [claim for claim in labelled if not claim.passages]
    numeric = 0
    numeric_ok = 0
    for claim in labelled:
        if isinstance(claim.value, Decimal):
            numeric += 1
            if number_in_text(claim.value, " ".join(passage.text for passage in claim.passages)):
                numeric_ok += 1
    return CitationReport(
        precision=len(true_positives) / len(supported) if supported else 1.0,
        recall=len(true_positives) / len(positives) if positives else 1.0,
        unsourced_rate=len(unsourced) / len(labelled) if labelled else 0.0,
        numeric_fidelity=numeric_ok / numeric if numeric else 1.0,
        n_claims=len(claims),
        n_labelled=len(labelled),
        n_supported=len(supported),
    )
