"""Provider boundary types."""

from datetime import datetime
from typing import Protocol

from pydantic import Field

from pramaan.domain.models import Bar, Contract, Document, Quote, Symbol


class ProviderHealth(Contract):
    name: str = Field(min_length=1)
    ok: bool
    latency_ms: int = Field(ge=0)
    detail: str = ""
    checked_at: datetime


class ProviderResult(Contract):
    documents: tuple[Document, ...] = ()
    quotes: tuple[Quote, ...] = ()
    bars: tuple[Bar, ...] = ()
    stale: bool = False
    error: str | None = None


class Provider(Protocol):
    name: str

    def health(self) -> ProviderHealth: ...

    def fetch(self, symbol: Symbol, as_of: datetime) -> ProviderResult: ...
