"""Paper broker fills."""

from collections.abc import Mapping
from decimal import Decimal

from pramaan.domain.models import Order, Portfolio, Position


def apply_fill(
    portfolio: Portfolio,
    order: Order,
    price: Decimal,
    *,
    sector: str,
    prices: Mapping[str, Decimal] | None = None,
) -> Portfolio:
    marks = dict(prices or {})
    marks[order.symbol] = price
    positions = list(portfolio.positions)
    cash = portfolio.cash
    index = next(
        (index for index, position in enumerate(positions) if position.symbol == order.symbol),
        None,
    )
    if order.side == "buy":
        cash -= Decimal(order.quantity) * price
        if index is None:
            positions.append(
                Position(
                    symbol=order.symbol,
                    quantity=order.quantity,
                    avg_price=price,
                    sector=sector,
                )
            )
        else:
            old = positions[index]
            total = old.quantity + order.quantity
            average = (old.avg_price * old.quantity + price * order.quantity) / total
            positions[index] = old.model_copy(update={"quantity": total, "avg_price": average})
    else:
        if index is None:
            raise ValueError("no position to sell")
        cash += Decimal(order.quantity) * price
        old = positions[index]
        remaining = old.quantity - order.quantity
        if remaining <= 0:
            positions.pop(index)
        else:
            positions[index] = old.model_copy(update={"quantity": remaining})
    nav = cash + sum(
        Decimal(position.quantity) * marks.get(position.symbol, position.avg_price)
        for position in positions
    )
    return Portfolio(
        cash=cash,
        positions=tuple(positions),
        nav=nav,
        peak_nav=max(portfolio.peak_nav, nav),
    )
