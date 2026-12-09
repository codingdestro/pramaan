"""Core types. The shapes refuse states the product must never produce."""

from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TrustTier = Literal[
    "exchange_filing",
    "company_release",
    "regulated_news",
    "social",
    "user_supplied",
]
ClaimStatus = Literal["supported", "contested", "rejected"]
AdmissionDecision = Literal["admit", "quarantine", "reject"]
Side = Literal["buy", "sell"]


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Passage(Contract):
    doc_id: str = Field(min_length=1)
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    text: str = Field(min_length=1)
    page: int | None = Field(default=None, ge=1)
    retrieved_at: datetime

    @model_validator(mode="after")
    def _offsets_ordered(self) -> "Passage":
        if self.char_end <= self.char_start:
            raise ValueError("char_end must be greater than char_start")
        return self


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
    id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    value: Decimal | str
    unit: str | None = None
    as_of: date
    passages: tuple[Passage, ...] = Field(min_length=1)
    status: ClaimStatus


class Admission(Contract):
    item_id: str = Field(min_length=1)
    tier: TrustTier
    decision: AdmissionDecision
    controls: tuple[str, ...] = ()
    reasons: tuple[str, ...] = Field(min_length=1)


class Forecast(Contract):
    question: str = Field(min_length=1)
    resolution_rule: str = Field(min_length=1)
    horizon_end: date
    probability: float = Field(gt=0, lt=1)
    base_rate: float | None = Field(default=None, ge=0, le=1)
    evidence: tuple[str, ...] = Field(min_length=1)
    as_of: datetime

    @model_validator(mode="after")
    def _horizon_after_as_of(self) -> "Forecast":
        if self.horizon_end <= self.as_of.date():
            raise ValueError("horizon_end must be after as_of")
        return self


class Order(Contract):
    symbol: str = Field(min_length=1)
    side: Side
    quantity: int = Field(gt=0)
    limit_price: Decimal = Field(gt=0)
    thesis_id: str = Field(min_length=1)


__all__ = [
    "Admission",
    "AdmissionDecision",
    "Claim",
    "ClaimStatus",
    "Contract",
    "Forecast",
    "Order",
    "Passage",
    "RawItem",
    "Side",
    "TrustTier",
]
