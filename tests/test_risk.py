from decimal import Decimal

from pramaan.domain.models import Order, Portfolio, Position
from pramaan.risk.broker import apply_fill
from pramaan.risk.limits import RiskEngine

PRICE = Decimal("100")


def a_portfolio(cash=100000, positions=(), nav=100000, peak=100000):
    return Portfolio(
        cash=Decimal(str(cash)),
        positions=positions,
        nav=Decimal(str(nav)),
        peak_nav=Decimal(str(peak)),
    )


def an_order(side="buy", quantity=10, price=PRICE):
    return Order(
        symbol="DEMO.NS",
        side=side,
        quantity=quantity,
        limit_price=price,
        thesis_id="t-1",
    )


def a_position(symbol="DEMO.NS", quantity=10, avg_price=PRICE, sector="tech"):
    return Position(
        symbol=symbol,
        quantity=quantity,
        avg_price=avg_price,
        sector=sector,
    )


def test_new_position_is_resized_to_five_percent():
    decision = RiskEngine().evaluate(
        an_order(quantity=100),
        a_portfolio(),
        price=PRICE,
        sector="tech",
        adv=10000,
    )

    assert decision.decision == "resize"
    assert decision.adjusted_quantity == 50
    assert decision.policy_id == "max_new_position"


def test_small_buy_is_allowed():
    decision = RiskEngine().evaluate(
        an_order(quantity=10),
        a_portfolio(),
        price=PRICE,
        sector="tech",
        adv=10000,
    )

    assert decision.decision == "allow"


def test_drawdown_blocks_buys():
    portfolio = a_portfolio(nav=80000, peak=100000)

    decision = RiskEngine().evaluate(
        an_order(quantity=10),
        portfolio,
        price=PRICE,
        sector="tech",
        adv=10000,
    )

    assert decision.decision == "reject"
    assert decision.policy_id == "drawdown_freeze"


def test_sell_cannot_exceed_holding():
    portfolio = a_portfolio(positions=(a_position(quantity=5),))

    decision = RiskEngine().evaluate(
        an_order(side="sell", quantity=10),
        portfolio,
        price=PRICE,
        sector="tech",
        adv=10000,
    )

    assert decision.decision == "reject"
    assert decision.policy_id == "insufficient_holding"


def test_liquidity_caps_an_order():
    decision = RiskEngine().evaluate(
        an_order(quantity=20),
        a_portfolio(),
        price=PRICE,
        sector="tech",
        adv=1000,
    )

    assert decision.decision == "resize"
    assert decision.adjusted_quantity == 10
    assert decision.policy_id == "liquidity_cap"


def test_sector_cap_resizes_an_order():
    portfolio = a_portfolio(
        cash=76000,
        positions=(a_position(symbol="OTHER.NS", quantity=240),),
    )

    decision = RiskEngine().evaluate(
        an_order(quantity=20),
        portfolio,
        price=PRICE,
        sector="tech",
        adv=10000,
    )

    assert decision.decision == "resize"
    assert decision.adjusted_quantity == 10
    assert decision.policy_id == "max_sector"


def test_cash_buffer_rejects_an_order():
    portfolio = a_portfolio(
        cash=5000,
        positions=(a_position(symbol="OTHER.NS", quantity=950, sector="financials"),),
    )

    decision = RiskEngine().evaluate(
        an_order(quantity=40),
        portfolio,
        price=PRICE,
        sector="tech",
        adv=10000,
    )

    assert decision.decision == "reject"
    assert decision.policy_id == "cash_buffer"


def test_broker_updates_cash_and_position():
    portfolio = a_portfolio()
    bought = apply_fill(
        portfolio,
        an_order(quantity=10),
        PRICE,
        sector="tech",
        prices={"DEMO.NS": PRICE},
    )

    assert bought.cash == Decimal("99000")
    assert bought.positions[0].quantity == 10
    assert bought.nav == Decimal("100000")

    sold = apply_fill(
        bought,
        an_order(side="sell", quantity=5),
        Decimal("110"),
        sector="tech",
        prices={"DEMO.NS": Decimal("110")},
    )

    assert sold.cash == Decimal("99550")
    assert sold.positions[0].quantity == 5
    assert sold.nav == Decimal("100100")
