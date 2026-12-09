"""Thread-safe token and cost ledger."""

from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock

from pramaan.llm.prices import PriceBook
from pramaan.observability.cost import UnknownModelError


@dataclass(frozen=True)
class UsageTotals:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0
    priced: bool = True


@dataclass(frozen=True)
class UsageRecord:
    stage: str
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cost_usd: float
    priced: bool
    at: datetime


def _totals(records: list[UsageRecord]) -> UsageTotals:
    return UsageTotals(
        calls=len(records),
        input_tokens=sum(record.input_tokens for record in records),
        output_tokens=sum(record.output_tokens for record in records),
        cache_read_tokens=sum(record.cache_read_tokens for record in records),
        cost_usd=sum(record.cost_usd for record in records),
        priced=all(record.priced for record in records),
    )


class UsageLedger:
    def __init__(self, prices: PriceBook) -> None:
        self._prices = prices
        self._records: list[UsageRecord] = []
        self._lock = Lock()

    def record(
        self,
        *,
        stage: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        at: datetime | None = None,
    ) -> UsageRecord:
        moment = at or datetime.now(UTC)
        try:
            cost = self._prices.cost(
                model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cache_read_tokens=cache_read_tokens,
                at=moment,
            )
            priced = True
        except UnknownModelError:
            cost = 0.0
            priced = False
        record = UsageRecord(
            stage=stage,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read_tokens,
            cost_usd=cost,
            priced=priced,
            at=moment,
        )
        with self._lock:
            self._records.append(record)
        return record

    def records(self) -> tuple[UsageRecord, ...]:
        with self._lock:
            return tuple(self._records)

    def totals(self) -> UsageTotals:
        return _totals(list(self.records()))

    def for_stage(self, stage: str) -> UsageTotals:
        return _totals([record for record in self.records() if record.stage == stage])

    def for_stages(self, stages: tuple[str, ...]) -> UsageTotals:
        wanted = set(stages)
        return _totals([record for record in self.records() if record.stage in wanted])
