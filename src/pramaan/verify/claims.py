"""Claim verification with deterministic checks and entailment."""

import re
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, Protocol

from langchain_core.language_models import BaseChatModel
from pydantic import Field

from pramaan.domain.models import Claim, ClaimStatus, Contract, Verification
from pramaan.util.json import parse_json_object

EntailmentLabel = Literal["entailed", "neutral", "contradicted"]
VerificationMethod = Literal["span", "numeric", "entailment", "cross_source", "derived"]
NUMBER_PATTERN = re.compile(r"\d[\d,]*(?:\.\d+)?")
STATUS_BY_LABEL: dict[EntailmentLabel, ClaimStatus] = {
    "entailed": "supported",
    "neutral": "contested",
    "contradicted": "rejected",
}


class EntailmentResult(Contract):
    label: EntailmentLabel
    score: float = Field(ge=0, le=1)
    reason: str = ""


class Entailment(Protocol):
    def check(self, premise: str, hypothesis: str) -> EntailmentResult: ...


class LlmEntailment:
    def __init__(self, model: BaseChatModel) -> None:
        self._model = model

    def check(self, premise: str, hypothesis: str) -> EntailmentResult:
        response = self._model.invoke(self._prompt(premise, hypothesis))
        payload = parse_json_object(str(response.content))
        label = payload.get("label")
        if label not in ("entailed", "neutral", "contradicted"):
            return EntailmentResult(label="neutral", score=0.0, reason="invalid model response")
        raw_score = payload.get("score", 0.0)
        try:
            score = float(raw_score) if isinstance(raw_score, (int, float, str)) else 0.0
        except ValueError:
            score = 0.0
        score = min(1.0, max(0.0, score))
        return EntailmentResult(
            label=label,
            score=score,
            reason=str(payload.get("reason", "")),
        )

    def _prompt(self, premise: str, hypothesis: str) -> str:
        return (
            "You are a strict entailment checker for financial claims. "
            "Return JSON only: "
            '{"label":"entailed|neutral|contradicted","score":0.0,"reason":"..."}. '
            "Entailed means the premise supports the hypothesis. "
            "Contradicted means the premise refutes it. "
            "Neutral means it does neither. "
            f"Premise:\n{premise}\nHypothesis:\n{hypothesis}"
        )


def _numbers(text: str) -> Iterator[Decimal]:
    for match in NUMBER_PATTERN.finditer(text):
        try:
            yield Decimal(match.group(0).replace(",", ""))
        except InvalidOperation:
            continue


def _number_in_text(value: Decimal, text: str) -> bool:
    return any(number == value for number in _numbers(text))


class ClaimVerifier:
    def __init__(self, entailment: Entailment | None = None) -> None:
        self._entailment = entailment

    def verify(self, claim: Claim, run_as_of: date) -> Claim:
        if claim.as_of > run_as_of:
            return self._result(claim, "rejected", "numeric", 0.0, ("claim date is after the run",))
        premise = " ".join(passage.text for passage in claim.passages)
        if claim.verification.method == "numeric":
            if isinstance(claim.value, Decimal) and not _number_in_text(claim.value, premise):
                return self._result(
                    claim,
                    "rejected",
                    "numeric",
                    0.0,
                    ("value is not present in the passage",),
                )
            return self._result(claim, "supported", "numeric", 1.0, ())
        if self._entailment is None:
            return self._result(claim, "contested", "span", 0.0, ("no entailment checker",))
        result = self._entailment.check(premise, f"{claim.predicate}: {claim.value}")
        notes = (result.reason,) if result.reason else ()
        return self._result(
            claim,
            STATUS_BY_LABEL[result.label],
            "entailment",
            result.score,
            notes,
        )

    def _result(
        self,
        claim: Claim,
        status: ClaimStatus,
        method: VerificationMethod,
        score: float,
        notes: tuple[str, ...],
    ) -> Claim:
        return claim.model_copy(
            update={
                "status": status,
                "verification": Verification(
                    method=method,
                    score=score,
                    checked_at=datetime.now(UTC),
                    notes=notes,
                ),
            }
        )


def verify_claims(
    claims: Sequence[Claim],
    run_as_of: date,
    entailment: Entailment | None = None,
) -> tuple[Claim, ...]:
    verifier = ClaimVerifier(entailment)
    return tuple(verifier.verify(claim, run_as_of) for claim in claims)
