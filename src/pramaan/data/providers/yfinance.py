"""Daily bars from yfinance, used as an NSE fallback."""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from time import perf_counter

from pramaan.data.providers.base import ProviderHealth, ProviderResult
from pramaan.domain.models import Bar, Quote, Symbol

IST = timezone(timedelta(hours=5, minutes=30))


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _decimal(value: object) -> Decimal | None:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def _price(value: object) -> Decimal | None:
    number = _decimal(value)
    if number is None:
        return None
    try:
        return number.quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _download(ticker: str, start: date, end: date) -> list[dict[str, object]]:
    import yfinance as yf

    frame = yf.Ticker(ticker).history(
        start=start.isoformat(), end=end.isoformat(), auto_adjust=True
    )
    return [
        {
            "date": index,
            "open": row["Open"],
            "high": row["High"],
            "low": row["Low"],
            "close": row["Close"],
            "volume": row["Volume"],
        }
        for index, row in frame.iterrows()
    ]


def _bar(symbol: Symbol, row: dict[str, object]) -> Bar | None:
    try:
        day = row["date"]
        if isinstance(day, datetime):
            day = day.date()
        if not isinstance(day, date):
            return None
        close = _price(row["close"])
        volume = _decimal(row["volume"])
        if close is None or close <= 0 or volume is None:
            return None
        open_price = _price(row["open"])
        high = _price(row["high"])
        low = _price(row["low"])
        return Bar(
            symbol=symbol,
            date=day,
            open=open_price if open_price is not None else Decimal("0"),
            high=high if high is not None else Decimal("0"),
            low=low if low is not None else Decimal("0"),
            close=close,
            volume=int(volume),
            source="yfinance",
        )
    except (KeyError, TypeError, ValueError):
        return None


class YFinanceProvider:
    name = "yfinance"

    def __init__(
        self,
        *,
        downloader: Callable[[str, date, date], list[dict[str, object]]] | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._downloader = downloader or _download
        self._clock = clock

    def fetch(self, symbol: Symbol, as_of: datetime) -> ProviderResult:
        try:
            rows = self._downloader(
                symbol,
                as_of.date() - timedelta(days=365),
                as_of.date() + timedelta(days=1),
            )
        except Exception as exc:
            return ProviderResult(error=str(exc))
        bars: list[Bar] = []
        for row in rows:
            bar = _bar(symbol, row)
            if bar is not None and bar.date <= as_of.date():
                bars.append(bar)
        bars.sort(key=lambda bar: bar.date)
        if not bars:
            return ProviderResult(stale=True)
        latest = bars[-1]
        change_pct = None
        if len(bars) >= 2:
            previous = bars[-2].close
            change_pct = float((latest.close - previous) / previous * 100)
        quote = Quote(
            symbol=symbol,
            price=latest.close,
            change_pct=change_pct,
            as_of=datetime.combine(latest.date, time(15, 30), tzinfo=IST),
            source=self.name,
        )
        return ProviderResult(bars=tuple(bars), quotes=(quote,), stale=True)

    def health(self) -> ProviderHealth:
        started = perf_counter()
        today = self._clock().date()
        try:
            rows = self._downloader(
                "RELIANCE.NS", today - timedelta(days=5), today + timedelta(days=1)
            )
            ok = bool(rows)
            detail = f"{len(rows)} bars"
        except Exception as exc:
            ok = False
            detail = str(exc)
        return ProviderHealth(
            name=self.name,
            ok=ok,
            latency_ms=int((perf_counter() - started) * 1000),
            detail=detail,
            checked_at=self._clock(),
        )
