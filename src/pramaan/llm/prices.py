"""Cached model prices and per-call cost math."""

import json
from datetime import UTC, datetime, time
from pathlib import Path

from pydantic import Field

from pramaan.domain.models import Contract
from pramaan.observability.cost import UnknownModelError

DEFAULT_PRICES = Path(__file__).with_name("prices.json")


def _is_peak(at: datetime) -> bool:
    utc = at.astimezone(UTC)
    if utc.weekday() >= 5:
        return False
    clock = utc.time()
    return time(1) <= clock < time(4) or time(6) <= clock < time(10)


class ModelPrice(Contract):
    name: str = Field(min_length=1)
    input_per_mtok: float = Field(ge=0)
    output_per_mtok: float = Field(ge=0)
    cache_read_per_mtok: float = Field(default=0.0, ge=0)
    peak_input_per_mtok: float | None = Field(default=None, ge=0)
    peak_output_per_mtok: float | None = Field(default=None, ge=0)
    note: str = ""

    def rates(self, at: datetime) -> tuple[float, float]:
        if (
            self.peak_input_per_mtok is not None
            and self.peak_output_per_mtok is not None
            and _is_peak(at)
        ):
            return self.peak_input_per_mtok, self.peak_output_per_mtok
        return self.input_per_mtok, self.output_per_mtok

    def cost(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        at: datetime,
    ) -> float:
        if input_tokens < 0 or output_tokens < 0 or cache_read_tokens < 0:
            raise ValueError("token counts cannot be negative")
        input_rate, output_rate = self.rates(at)
        cached = min(cache_read_tokens, input_tokens)
        fresh = input_tokens - cached
        return (
            fresh / 1_000_000 * input_rate
            + cached / 1_000_000 * self.cache_read_per_mtok
            + output_tokens / 1_000_000 * output_rate
        )


class PriceTable(Contract):
    source: str = Field(min_length=1)
    fetched_at: datetime
    currency: str = "USD"
    unit: str = "per_million_tokens"
    models: dict[str, ModelPrice]


class PriceBook:
    def __init__(self, table: PriceTable) -> None:
        self._table = table

    @classmethod
    def load(cls, path: Path = DEFAULT_PRICES) -> "PriceBook":
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(PriceTable.model_validate(raw))

    @classmethod
    def empty(cls) -> "PriceBook":
        return cls(
            PriceTable(
                source="unavailable",
                fetched_at=datetime.now(UTC),
                models={},
            )
        )

    @property
    def source(self) -> str:
        return self._table.source

    @property
    def fetched_at(self) -> datetime:
        return self._table.fetched_at

    def price(self, model: str) -> ModelPrice | None:
        return self._table.models.get(model)

    def cost(
        self,
        model: str,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        at: datetime | None = None,
    ) -> float:
        price = self.price(model)
        if price is None:
            raise UnknownModelError(model)
        return price.cost(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read_tokens,
            at=at or datetime.now(UTC),
        )
