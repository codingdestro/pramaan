from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from pramaan.data.providers.yfinance import YFinanceProvider

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def rows():
    return [
        {
            "date": date(2026, 12, 8),
            "open": 100,
            "high": 105,
            "low": 99,
            "close": 104,
            "volume": 1000,
        },
        {
            "date": date(2026, 12, 9),
            "open": 104,
            "high": 110,
            "low": 103,
            "close": 108,
            "volume": 1200,
        },
        {
            "date": date(2026, 12, 10),
            "open": 108,
            "high": 111,
            "low": 107,
            "close": 109,
            "volume": 900,
        },
    ]


def a_provider(data=None, error=None):
    def downloader(ticker, start, end):
        if error is not None:
            raise RuntimeError(error)
        return rows() if data is None else data

    return YFinanceProvider(downloader=downloader)


def test_fetch_returns_bars_up_to_as_of():
    result = a_provider().fetch("RELIANCE.NS", NOW)

    assert result.error is None
    assert [bar.date for bar in result.bars] == [date(2026, 12, 8), date(2026, 12, 9)]
    assert result.bars[-1].close == Decimal("108")
    assert result.stale is True
    assert result.quotes[0].price == Decimal("108")
    assert result.quotes[0].change_pct == pytest.approx((108 - 104) / 104 * 100)


def test_fetch_returns_a_market_document():
    result = a_provider().fetch("RELIANCE.NS", NOW)

    assert len(result.documents) == 1
    document = result.documents[0]
    assert document.source == "yfinance"
    assert document.tier == "regulated_news"
    assert document.symbols == ("RELIANCE.NS",)
    assert "last closed at 108.00" in document.text
    assert "The high was 110.00" in document.text


def test_prices_are_quantized_to_paise():
    data = [
        {
            "date": date(2026, 12, 9),
            "open": 100.123456,
            "high": 105.987654,
            "low": 99.111111,
            "close": 104.987654,
            "volume": 1,
        }
    ]

    bar = a_provider(data).fetch("RELIANCE.NS", NOW).bars[0]

    assert bar.open == Decimal("100.12")
    assert bar.high == Decimal("105.99")
    assert bar.low == Decimal("99.11")
    assert bar.close == Decimal("104.99")


def test_fetch_reports_a_downloader_error():
    result = a_provider(error="down").fetch("RELIANCE.NS", NOW)

    assert result.bars == ()
    assert result.documents == ()
    assert result.error is not None
    assert "down" in result.error


def test_fetch_skips_a_zero_close():
    data = [
        {
            "date": date(2026, 12, 9),
            "open": 1,
            "high": 1,
            "low": 1,
            "close": 0,
            "volume": 1,
        }
    ]

    result = a_provider(data).fetch("RELIANCE.NS", NOW)

    assert result.bars == ()
    assert result.quotes == ()
    assert result.documents == ()


def test_health_reports_ok():
    health = a_provider().health()

    assert health.ok is True
    assert health.name == "yfinance"
    assert "3" in health.detail
