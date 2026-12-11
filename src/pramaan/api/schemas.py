"""API request and response contracts."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, HttpUrl

from pramaan.data.providers.base import ProviderHealth
from pramaan.domain.models import (
    Admission,
    AgentView,
    ClaimId,
    ClaimStatus,
    Contract,
    DocId,
    Refusal,
    RunId,
    Symbol,
    Thesis,
    TraceEvent,
    TrustTier,
    VerdictKind,
)


class RunRequest(Contract):
    symbol: Symbol
    as_of: datetime | None = None
    item: str | None = None
    tier: TrustTier = "user_supplied"
    source: str = "api"
    base_rate: float = Field(default=0.5, gt=0, lt=1)
    base_rate_n: int = Field(default=0, ge=0)
    horizon_days: int = Field(default=28, ge=7, le=365)
    provider_mode: Literal["snapshot", "live"] = "snapshot"
    url: HttpUrl | None = None


class FeedRequest(Contract):
    item: str = Field(min_length=1)
    tier: TrustTier = "user_supplied"
    source: str = "api"


class SentenceView(Contract):
    text: str = Field(min_length=1)
    kind: VerdictKind
    claim_ids: tuple[ClaimId, ...] = ()
    risk_policy_ids: tuple[str, ...] = ()


class SectionView(Contract):
    title: str = Field(min_length=1)
    sentences: tuple[SentenceView, ...] = Field(min_length=1)


class VerdictView(Contract):
    symbol: Symbol
    probability: float = Field(gt=0, lt=1)
    base_rate: float | None = Field(default=None, gt=0, lt=1)
    base_rate_n: int = Field(ge=0)
    horizon_end: date
    sections: tuple[SectionView, ...] = Field(min_length=1)
    disclosures: tuple[str, ...] = Field(min_length=1)
    grade: float
    policy_passed: bool
    replay: bool = False
    run_id: RunId | None = None
    as_of: datetime | None = None
    tier: TrustTier | None = None
    cost_usd: float = Field(default=0.0, ge=0)
    question: str | None = None
    resolution_rule: str | None = None
    thesis: Thesis | None = None
    panel: tuple[AgentView, ...] = ()


class RunStatus(Contract):
    id: RunId
    symbol: Symbol
    as_of: datetime
    status: Literal["queued", "running", "done", "failed"]
    parent_run_id: RunId | None = None
    verdict: VerdictView | None = None
    refusal: Refusal | None = None
    trace: tuple[TraceEvent, ...] = ()
    cost_usd: float = Field(default=0.0, ge=0)
    error: str | None = None
    quarantined: tuple[str, ...] = ()
    suspicious: tuple[str, ...] = ()
    replay: bool = False
    provider_mode: Literal["snapshot", "live"] = "snapshot"
    sources: tuple[str, ...] = ()
    stale: bool = False
    provider_errors: tuple[str, ...] = ()
    admissions: tuple[Admission, ...] = ()
    url: HttpUrl | None = None


class PassageView(Contract):
    doc_id: DocId
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    text: str = Field(min_length=1)
    page: int | None = Field(default=None, ge=1)


class ClaimView(Contract):
    id: ClaimId
    subject: Symbol
    predicate: str = Field(min_length=1)
    value: str
    unit: str | None = None
    as_of: date
    tier: TrustTier
    status: ClaimStatus
    passages: tuple[PassageView, ...] = Field(min_length=1)
    before: str = ""
    after: str = ""
    title: str | None = None
    url: str | None = None
    source: str | None = None
    content_hash: str | None = None
    fetched_at: datetime | None = None


class DiffView(Contract):
    parent_run_id: RunId
    child_run_id: RunId
    added_claims: tuple[ClaimId, ...] = ()
    removed_claims: tuple[ClaimId, ...] = ()
    probability_before: float | None = None
    probability_after: float | None = None
    quarantined: tuple[str, ...] = ()
    suspicious: tuple[str, ...] = ()


class ModelStatus(Contract):
    role: str = Field(min_length=1)
    model: str = Field(min_length=1)
    endpoint: str = Field(min_length=1)
    cheap_mode: bool


class HealthView(Contract):
    ok: bool
    providers: tuple[ProviderHealth, ...]
    models: tuple[ModelStatus, ...]
