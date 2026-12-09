"""Stress scenarios and tail risk."""

from collections.abc import Mapping, Sequence
from decimal import Decimal
from math import floor

from pydantic import Field

from pramaan.domain.models import Contract, Portfolio


class StressResult(Contract):
    name: str = Field(min_length=1)
    loss: Decimal = Field(ge=0)
    loss_pct: float = Field(ge=0, le=1)
    nav_after: Decimal = Field(ge=0)


def portfolio_value(portfolio: Portfolio, prices: Mapping[str, Decimal]) -> Decimal:
    return sum(
        (
            Decimal(position.quantity) * prices.get(position.symbol, position.avg_price)
            for position in portfolio.positions
        ),
        Decimal("0"),
    )


def drawdown(portfolio: Portfolio) -> float:
    if portfolio.peak_nav <= 0:
        return 0.0
    return max(0.0, 1 - float(portfolio.nav / portfolio.peak_nav))


def _stress(
    name: str,
    portfolio: Portfolio,
    prices: Mapping[str, Decimal],
    shocks: Mapping[str, float],
) -> StressResult:
    before = portfolio_value(portfolio, prices)
    loss = sum(
        (
            Decimal(position.quantity)
            * prices.get(position.symbol, position.avg_price)
            * Decimal(str(abs(shocks.get(position.symbol, 0.0))))
            for position in portfolio.positions
            if shocks.get(position.symbol, 0.0) < 0
        ),
        Decimal("0"),
    )
    loss_pct = float(loss / before) if before > 0 else 0.0
    return StressResult(
        name=name,
        loss=loss,
        loss_pct=min(1.0, loss_pct),
        nav_after=max(Decimal("0"), before - loss),
    )


def sector_shock(
    portfolio: Portfolio,
    prices: Mapping[str, Decimal],
    sector: str,
    pct: float,
) -> StressResult:
    shocks = {position.symbol: pct for position in portfolio.positions if position.sector == sector}
    return _stress(f"sector:{sector}", portfolio, prices, shocks)


def single_name_shock(
    portfolio: Portfolio,
    prices: Mapping[str, Decimal],
    symbol: str,
    pct: float,
) -> StressResult:
    return _stress(f"name:{symbol}", portfolio, prices, {symbol: pct})


def stress_suite(portfolio: Portfolio, prices: Mapping[str, Decimal]) -> tuple[StressResult, ...]:
    symbols = {position.symbol for position in portfolio.positions}
    return (
        _stress("index:-10%", portfolio, prices, {s: -0.10 for s in symbols}),
        sector_shock(portfolio, prices, "financials", -0.05),
        sector_shock(portfolio, prices, "tech", -0.15),
        single_name_shock(portfolio, prices, "DEMO.NS", -0.20),
        _stress("liquidity:-3%", portfolio, prices, {s: -0.03 for s in symbols}),
        _stress("correlation:-8%", portfolio, prices, {s: -0.08 for s in symbols}),
    )


def value_at_risk(returns: Sequence[float], confidence: float = 0.95) -> tuple[float, float]:
    if not returns:
        return 0.0, 0.0
    ordered = sorted(returns)
    index = max(0, floor((1 - confidence) * len(ordered)) - 1)
    var = max(0.0, -ordered[index])
    tail = ordered[: index + 1]
    cvar = max(0.0, -sum(tail) / len(tail))
    return var, cvar


def conditional_var(returns: Sequence[float], confidence: float = 0.95) -> float:
    return value_at_risk(returns, confidence)[1]
