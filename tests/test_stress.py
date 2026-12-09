from decimal import Decimal

import pytest

from pramaan.domain.models import Portfolio, Position
from pramaan.risk.stress import (
    drawdown,
    sector_shock,
    single_name_shock,
    stress_suite,
    value_at_risk,
)

PRICE = Decimal("100")


def a_portfolio():
    positions = (
        Position(
            symbol="DEMO.NS",
            quantity=600,
            avg_price=PRICE,
            sector="tech",
        ),
        Position(
            symbol="BANK.NS",
            quantity=400,
            avg_price=PRICE,
            sector="financials",
        ),
    )
    return Portfolio(
        cash=Decimal("0"),
        positions=positions,
        nav=Decimal("100000"),
        peak_nav=Decimal("100000"),
    )


def test_drawdown_is_peak_to_trough():
    portfolio = a_portfolio()

    assert drawdown(portfolio) == 0.0


def test_sector_shock_reports_loss():
    result = sector_shock(a_portfolio(), {"DEMO.NS": PRICE, "BANK.NS": PRICE}, "tech", -0.15)

    assert result.loss == Decimal("9000")
    assert result.loss_pct == pytest.approx(0.09)


def test_single_name_shock_reports_loss():
    result = single_name_shock(
        a_portfolio(), {"DEMO.NS": PRICE, "BANK.NS": PRICE}, "DEMO.NS", -0.20
    )

    assert result.loss == Decimal("12000")
    assert result.loss_pct == pytest.approx(0.12)


def test_stress_suite_returns_scenarios():
    results = stress_suite(a_portfolio(), {"DEMO.NS": PRICE, "BANK.NS": PRICE})

    assert len(results) >= 4
    assert all(result.loss >= 0 for result in results)


def test_value_at_risk_and_cvar():
    returns = [-0.10, -0.05, 0.02, 0.03]

    var, cvar = value_at_risk(returns, confidence=0.95)

    assert var == pytest.approx(0.10)
    assert cvar >= var
