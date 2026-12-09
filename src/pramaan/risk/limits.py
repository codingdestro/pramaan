"""Deterministic paper risk engine."""

from collections.abc import Mapping
from decimal import Decimal

from pramaan.domain.models import Contract, Order, Portfolio, RiskDecision


class RiskLimits(Contract):
    max_position: float = 0.08
    max_sector: float = 0.25
    max_new_position: float = 0.05
    max_turnover: float = 0.20
    max_drawdown: float = 0.12
    cash_buffer: float = 0.05
    liquidity_cap: float = 0.01


class RiskEngine:
    def __init__(self, limits: RiskLimits | None = None) -> None:
        self._limits = limits or RiskLimits()

    def evaluate(
        self,
        order: Order,
        portfolio: Portfolio,
        *,
        price: Decimal,
        sector: str,
        adv: int,
        prices: Mapping[str, Decimal] | None = None,
    ) -> RiskDecision:
        limits = self._limits
        marks = dict(prices or {})
        marks.setdefault(order.symbol, price)
        nav = portfolio.nav
        if nav <= 0:
            return self._reject(order, "portfolio", "portfolio has no value")
        drawdown_value = 1 - float(nav / portfolio.peak_nav) if portfolio.peak_nav > 0 else 0.0
        if order.side == "buy" and drawdown_value >= limits.max_drawdown:
            return self._reject(
                order, "drawdown_freeze", f"drawdown {drawdown_value:.0%} above limit"
            )
        held = sum(
            position.quantity for position in portfolio.positions if position.symbol == order.symbol
        )
        if order.side == "sell":
            if order.quantity > held:
                return self._reject(order, "insufficient_holding", "sell exceeds the position")
            cap = int(Decimal(str(limits.max_turnover)) * nav / price)
            allowed = min(order.quantity, cap)
            if allowed <= 0:
                return self._reject(order, "max_turnover", "no quantity within turnover limit")
            if allowed < order.quantity:
                return self._resize(order, allowed, "max_turnover")
            return self._allow(order)
        cash_available = portfolio.cash - Decimal(str(limits.cash_buffer)) * nav
        caps: list[tuple[str, int]] = [
            ("cash_buffer", int(max(Decimal("0"), cash_available) / price))
        ]
        current_value = Decimal(held) * price
        if held == 0:
            caps.append(
                (
                    "max_new_position",
                    int(Decimal(str(limits.max_new_position)) * nav / price),
                )
            )
        caps.append(
            (
                "max_position",
                int((Decimal(str(limits.max_position)) * nav - current_value) / price),
            )
        )
        sector_value = sum(
            Decimal(position.quantity) * marks.get(position.symbol, position.avg_price)
            for position in portfolio.positions
            if position.sector == sector
        )
        caps.append(
            (
                "max_sector",
                int((Decimal(str(limits.max_sector)) * nav - sector_value) / price),
            )
        )
        caps.append(("liquidity_cap", int(adv * limits.liquidity_cap)))
        caps.append(("max_turnover", int(Decimal(str(limits.max_turnover)) * nav / price)))
        allowed = min(order.quantity, *(cap for _, cap in caps))
        if allowed <= 0:
            policy = min(caps, key=lambda item: item[1])[0]
            return self._reject(order, policy, "no quantity within limits")
        if allowed < order.quantity:
            policy = min(caps, key=lambda item: item[1])[0]
            return self._resize(order, allowed, policy)
        return self._allow(order)

    def _reject(self, order: Order, policy: str, reason: str) -> RiskDecision:
        return RiskDecision(
            order=order,
            decision="reject",
            policy_id=policy,
            reasons=(reason,),
            adjusted_quantity=None,
        )

    def _resize(self, order: Order, quantity: int, policy: str) -> RiskDecision:
        return RiskDecision(
            order=order,
            decision="resize",
            policy_id=policy,
            reasons=(f"resized to {quantity} shares",),
            adjusted_quantity=quantity,
        )

    def _allow(self, order: Order) -> RiskDecision:
        return RiskDecision(
            order=order,
            decision="allow",
            policy_id="within_limits",
            reasons=("order within limits",),
            adjusted_quantity=None,
        )
