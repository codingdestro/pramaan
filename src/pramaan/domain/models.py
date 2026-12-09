"""Core types. The shapes refuse states the product must never produce."""

from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

DocId = Annotated[str, StringConstraints(pattern=r"^doc_[0-9a-f]{16}$")]
ClaimId = Annotated[str, StringConstraints(pattern=r"^clm_[0-9a-f]{16}$")]
RunId = Annotated[str, StringConstraints(pattern=r"^run_[0-9a-f]{16}$")]
Symbol = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9&.\-]+\.(NS|BO)$")]

TrustTier = Literal[
    "exchange_filing",
    "company_release",
    "regulated_news",
    "social",
    "user_supplied",
]
ClaimStatus = Literal["extracted", "supported", "contested", "rejected"]
AdmissionDecision = Literal["admit", "quarantine", "reject"]
Side = Literal["buy", "sell"]
VerdictKind = Literal["claim", "risk", "disclosure", "quote"]


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RunContext(Contract):
    id: RunId
    symbol: Symbol
    as_of: datetime
    mode: Literal["live", "backtest", "replay"]
    parent_run_id: RunId | None = None


class Document(Contract):
    id: DocId
    tier: TrustTier
    source: str = Field(min_length=1)
    url: str | None = None
    title: str = Field(min_length=1)
    symbols: tuple[Symbol, ...] = ()
    published_at: datetime
    fetched_at: datetime
    content_hash: str = Field(min_length=64, max_length=64)
    mime: str = Field(min_length=1)
    text: str = Field(min_length=1)

    @model_validator(mode="after")
    def _timestamps_aware(self) -> "Document":
        if self.published_at.tzinfo is None or self.fetched_at.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        return self


class Passage(Contract):
    id: str = Field(min_length=1)
    doc_id: DocId
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    text: str = Field(min_length=1)
    page: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _offsets_ordered(self) -> "Passage":
        if self.char_end <= self.char_start:
            raise ValueError("char_end must be greater than char_start")
        return self


class Verification(Contract):
    method: Literal["span", "numeric", "entailment", "cross_source", "derived"]
    score: float = Field(ge=0, le=1)
    checked_at: datetime
    notes: tuple[str, ...] = ()


class Quote(Contract):
    symbol: Symbol
    price: Decimal = Field(gt=0)
    change_pct: float | None = None
    as_of: datetime
    source: str = Field(min_length=1)


class Bar(Contract):
    symbol: Symbol
    date: date
    open: Decimal = Field(ge=0)
    high: Decimal = Field(ge=0)
    low: Decimal = Field(ge=0)
    close: Decimal = Field(gt=0)
    volume: int = Field(ge=0)
    source: str = Field(min_length=1)


class RawItem(Contract):
    id: str = Field(min_length=1)
    tier: TrustTier
    source: str = Field(min_length=1)
    text: str = Field(min_length=1)
    content_hash: str = Field(min_length=64, max_length=64)
    fetched_at: datetime
    url: str | None = None

    @classmethod
    def from_text(
        cls,
        *,
        item_id: str,
        tier: TrustTier,
        source: str,
        text: str,
        fetched_at: datetime,
        url: str | None = None,
    ) -> "RawItem":
        return cls(
            id=item_id,
            tier=tier,
            source=source,
            text=text,
            content_hash=sha256(text.encode("utf-8")).hexdigest(),
            fetched_at=fetched_at,
            url=url,
        )


class Claim(Contract):
    id: ClaimId
    subject: Symbol
    predicate: str = Field(min_length=1)
    value: Decimal | str
    unit: str | None = None
    as_of: date
    tier: TrustTier
    passages: tuple[Passage, ...] = Field(min_length=1)
    status: ClaimStatus
    verification: Verification


class Conflict(Contract):
    subject: Symbol
    predicate: str = Field(min_length=1)
    claim_ids: tuple[ClaimId, ...] = Field(min_length=2)
    values: tuple[str, ...] = Field(min_length=2)
    resolution: Literal["unresolved", "preferred"]

    @model_validator(mode="after")
    def _values_match_claims(self) -> "Conflict":
        if len(self.values) != len(self.claim_ids):
            raise ValueError("values must align with claim_ids")
        return self


class Admission(Contract):
    item_id: str = Field(min_length=1)
    tier: TrustTier
    decision: AdmissionDecision
    controls: tuple[str, ...] = ()
    reasons: tuple[str, ...] = Field(min_length=1)


class EvidenceBundle(Contract):
    symbol: Symbol
    as_of: datetime
    claims: tuple[Claim, ...]
    conflicts: tuple[Conflict, ...]
    passages: tuple[Passage, ...]
    truncated: bool
    token_estimate: int = Field(ge=0)


class Argument(Contract):
    text: str = Field(min_length=1)
    claim_ids: tuple[ClaimId, ...] = Field(min_length=1)
    kind: Literal["thesis", "risk", "counter"]


class AgentView(Contract):
    role: Literal["bull", "bear", "risk"]
    stance: Literal["positive", "negative", "cautious"]
    arguments: tuple[Argument, ...]
    assumptions: tuple[str, ...]
    open_questions: tuple[str, ...]
    confidence: float = Field(gt=0, lt=1)


class Thesis(Contract):
    statement: str = Field(min_length=1)
    drivers: tuple[Argument, ...]
    dissent: tuple[Argument, ...]
    what_would_change_mind: tuple[str, ...]
    evidence_gaps: tuple[str, ...]
    claim_ids: tuple[ClaimId, ...] = Field(min_length=1)


class Forecast(Contract):
    question: str = Field(min_length=1)
    resolution_rule: str = Field(min_length=1)
    horizon_end: date
    probability: float = Field(gt=0, lt=1)
    base_rate: float | None = Field(default=None, ge=0, le=1)
    base_rate_n: int | None = Field(default=None, ge=0)
    evidence: tuple[ClaimId, ...] = Field(min_length=1)
    as_of: datetime

    @model_validator(mode="after")
    def _horizon_after_as_of(self) -> "Forecast":
        if self.horizon_end <= self.as_of.date():
            raise ValueError("horizon_end must be after as_of")
        return self


class Position(Contract):
    symbol: Symbol
    quantity: int = Field(gt=0)
    avg_price: Decimal = Field(gt=0)
    sector: str = Field(min_length=1)


class Portfolio(Contract):
    cash: Decimal = Field(ge=0)
    positions: tuple[Position, ...]
    nav: Decimal = Field(gt=0)
    peak_nav: Decimal = Field(gt=0)


class Order(Contract):
    symbol: Symbol
    side: Side
    quantity: int = Field(gt=0)
    limit_price: Decimal = Field(gt=0)
    thesis_id: str = Field(min_length=1)


class RiskDecision(Contract):
    decision: Literal["allow", "reject", "resize"]
    order: Order
    policy_id: str = Field(min_length=1)
    reasons: tuple[str, ...] = Field(min_length=1)
    adjusted_quantity: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _resize_needs_a_quantity(self) -> "RiskDecision":
        if self.decision == "resize" and self.adjusted_quantity is None:
            raise ValueError("resize requires adjusted_quantity")
        return self


class SupportedSentence(Contract):
    text: str = Field(min_length=1)
    kind: VerdictKind
    claim_ids: tuple[ClaimId, ...] = ()
    risk_policy_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _support_matches_kind(self) -> "SupportedSentence":
        if self.kind == "claim" and not self.claim_ids:
            raise ValueError("claim sentences need claim_ids")
        if self.kind == "risk" and not self.risk_policy_ids:
            raise ValueError("risk sentences need risk_policy_ids")
        return self


class VerdictSection(Contract):
    title: str = Field(min_length=1)
    sentences: tuple[SupportedSentence, ...] = Field(min_length=1)


class Verdict(Contract):
    symbol: Symbol
    forecast: Forecast
    thesis: Thesis
    sections: tuple[VerdictSection, ...] = Field(min_length=1)
    disclosures: tuple[str, ...] = Field(min_length=1)
    cost_usd: float = Field(ge=0)


class Refusal(Contract):
    symbol: Symbol
    reason: str = Field(min_length=1)
    missing: tuple[str, ...] = Field(min_length=1)
    admissions: tuple[Admission, ...]
    disclosures: tuple[str, ...] = Field(min_length=1)


class PolicyVerdict(Contract):
    passed: bool
    violations: tuple[str, ...]
    checked_at: datetime

    @model_validator(mode="after")
    def _failure_states_a_violation(self) -> "PolicyVerdict":
        if not self.passed and not self.violations:
            raise ValueError("a failed policy verdict needs violations")
        return self


class TraceEvent(Contract):
    seq: int = Field(ge=0)
    stage: str = Field(min_length=1)
    payload: dict[str, object] = Field(default_factory=dict)
    at: datetime
    duration_ms: int = Field(ge=0)
    cost_usd: float = Field(ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cache_read_tokens: int = Field(default=0, ge=0)


__all__ = [
    "Admission",
    "AdmissionDecision",
    "AgentView",
    "Argument",
    "Bar",
    "Claim",
    "ClaimId",
    "ClaimStatus",
    "Conflict",
    "Contract",
    "DocId",
    "Document",
    "EvidenceBundle",
    "Forecast",
    "Order",
    "Passage",
    "PolicyVerdict",
    "Portfolio",
    "Position",
    "Quote",
    "RawItem",
    "Refusal",
    "RiskDecision",
    "RunContext",
    "RunId",
    "Side",
    "SupportedSentence",
    "Symbol",
    "Thesis",
    "TraceEvent",
    "TrustTier",
    "Verdict",
    "VerdictKind",
    "VerdictSection",
    "Verification",
]
