"""Token accounting with an injected price table."""

from collections.abc import Mapping
from dataclasses import dataclass


class UnknownModelError(LookupError):
    pass


class BudgetExceeded(RuntimeError):
    def __init__(self, total_usd: float, budget_usd: float) -> None:
        super().__init__(f"budget exceeded: spent {total_usd:.6f} of {budget_usd:.6f}")
        self.total_usd = total_usd
        self.budget_usd = budget_usd


@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float


class CostMeter:
    def __init__(self, prices: Mapping[str, Price], budget_usd: float | None = None) -> None:
        self._prices = dict(prices)
        self._budget_usd = budget_usd
        self._total_usd = 0.0

    @property
    def total_usd(self) -> float:
        return self._total_usd

    def record(self, model: str, *, input_tokens: int, output_tokens: int) -> float:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts cannot be negative")
        price = self._prices.get(model)
        if price is None:
            raise UnknownModelError(model)
        cost = (
            input_tokens / 1_000_000 * price.input_per_mtok
            + output_tokens / 1_000_000 * price.output_per_mtok
        )
        self._total_usd += cost
        if self._budget_usd is not None and self._total_usd > self._budget_usd:
            raise BudgetExceeded(self._total_usd, self._budget_usd)
        return cost
